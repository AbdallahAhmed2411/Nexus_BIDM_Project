/* =============================================================================
   BIDM Project - ASOS-Style Orders Data Warehouse
   File        : 02_silver.sql
   Milestone   : M2 - Silver Layer (Cleaning + Type Conversion + Calculated Columns)
   Hand-off to : M3 (Gold Layer), M4, M5, M6
   Dialect     : T-SQL (SQL Server 2017+)
   Source      : ASOS_DWH.bronze.orders_raw      (read-only - never modified here)
   Target      : ASOS_DWH.silver.orders_clean    (one row per order line)
   ---------------------------------------------------------------------------
   WHAT THIS SCRIPT DOES
     1. Creates the silver schema and silver.orders_clean (only if missing).
     2. Reads bronze.orders_raw, cleans + casts it into a temp table (#typed).
     3. Stops with a clear error if anything cannot be cleaned safely
        (unknown country/category/status, failed number/date conversion,
         discount % outside the documented bands).
     4. Removes duplicate order lines (logical key = order_id + product_id)
        and reports the real duplicate count vs. the expected 150.
     5. Adds the calculated columns and reloads silver.orders_clean inside ONE
        transaction (DELETE + INSERT) -> safe to run again and again.
     6. SECTION 3 = simple validation queries (read-only).

   HOW TO RUN
     Run 01_bronze.sql first (Bronze must hold 16,796 rows), then run this whole
     file in SSMS / Azure Data Studio, or:  sqlcmd -i 02_silver.sql

   BUSINESS RULES USED (from the project documents / diagrams)
     gross_amount    = unit_price * quantity
     discount_amount = gross_amount * discount_pct / 100
     net_amount      = gross_amount - discount_amount
     age_group       : 18-24 | 25-34 | 35-44 | 45+ | Unknown (age is NULL)
     discount_band   : No discount (0) | Low (10-20) | Medium (25-30) | High (40-50)
     is_returned     = 1 when order_status = 'Returned'
     is_discounted   = 1 when discount_pct > 0
     NULLs           : customer_age and customer_rating stay NULL;
                       payment_method NULL/blank -> 'Unknown'
   ============================================================================= */

USE ASOS_DWH;
GO

/* =============================================================================
   SECTION 1 - SCHEMA + TARGET TABLE
   Data types follow the Gold star-schema diagram (ERD).
   ============================================================================= */
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'silver')
    EXEC (N'CREATE SCHEMA silver AUTHORIZATION dbo;');
GO

IF OBJECT_ID(N'silver.orders_clean', N'U') IS NULL
BEGIN
    CREATE TABLE silver.orders_clean
    (
        -- ---- cleaned source columns ----
        order_id          VARCHAR(12)    NOT NULL,
        order_date        DATE           NOT NULL,
        customer_id       VARCHAR(10)    NOT NULL,
        customer_age      TINYINT        NULL,        -- NULL kept on purpose
        customer_gender   VARCHAR(10)    NOT NULL,
        customer_country  VARCHAR(30)    NOT NULL,
        product_id        VARCHAR(10)    NOT NULL,
        product_name      NVARCHAR(60)   NOT NULL,
        category          VARCHAR(30)    NOT NULL,
        sub_category      VARCHAR(30)    NOT NULL,
        unit_price        DECIMAL(10,2)  NOT NULL,
        quantity          TINYINT        NOT NULL,
        discount_pct      TINYINT        NOT NULL,
        payment_method    VARCHAR(30)    NOT NULL,    -- missing -> 'Unknown'
        device            VARCHAR(20)    NOT NULL,
        order_status      VARCHAR(15)    NOT NULL,
        customer_rating   TINYINT        NULL,        -- NULL kept on purpose (no imputation)

        -- ---- calculated columns ----
        gross_amount      DECIMAL(12,2)  NOT NULL,
        discount_amount   DECIMAL(12,2)  NOT NULL,
        net_amount        DECIMAL(12,2)  NOT NULL,
        order_year        INT            NOT NULL,
        order_quarter     INT            NOT NULL,
        order_month       INT            NOT NULL,
        order_day         INT            NOT NULL,
        age_group         VARCHAR(10)    NOT NULL,
        discount_band     VARCHAR(20)    NOT NULL,
        is_discounted     BIT            NOT NULL,
        is_returned       BIT            NOT NULL,

        -- ---- audit columns (copied from Bronze) + Silver load time ----
        load_datetime        DATETIME2(3)  NOT NULL,
        source_file          NVARCHAR(260) NOT NULL,
        silver_load_datetime DATETIME2(3)  NOT NULL
                             CONSTRAINT DF_orders_clean_silver_load DEFAULT (SYSDATETIME()),

        -- logical key = grain (one row per order line); makes duplicates impossible
        CONSTRAINT PK_orders_clean PRIMARY KEY (order_id, product_id)
    );
END
GO


/* =============================================================================
   SECTION 2 - CLEAN + LOAD  (one batch, so the variables stay in scope)
   ============================================================================= */
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @expected_duplicates INT = 150;     -- from Bronze profiling (01_bronze.sql section 5.3)
DECLARE @bronze_rows         INT;
DECLARE @distinct_keys       INT;
DECLARE @dup_by_key          INT;           -- extra copies by order_id + product_id
DECLARE @dup_exact           INT;           -- extra copies of fully identical rows
DECLARE @bad_required        INT;
DECLARE @bad_numeric         INT;
DECLARE @bad_country         INT;
DECLARE @bad_category        INT;
DECLARE @bad_status          INT;
DECLARE @bad_band            INT;
DECLARE @age_under_18        INT;
DECLARE @silver_rows         INT;
DECLARE @msg                 NVARCHAR(1000);

IF OBJECT_ID(N'tempdb..#typed') IS NOT NULL DROP TABLE #typed;

BEGIN TRY

    /* ---------- STEP 1 : clean + type-convert Bronze into #typed ----------------
       - every text value is trimmed; blank text becomes NULL
       - TRY_CAST / TRY_CONVERT never fail: a bad value becomes NULL and is caught in STEP 2
       - country / category / order_status: ignore case, spaces, dots, hyphens, apostrophes,
         then map to the official label. Unknown values become NULL and are caught in STEP 2.
       - Bronze is only READ here.                                                          */
    SELECT
        NULLIF(LTRIM(RTRIM(b.order_id)),    N'')                                    AS order_id,
        TRY_CONVERT(DATE, NULLIF(LTRIM(RTRIM(b.order_date)), N''), 23)              AS order_date,       -- yyyy-mm-dd
        NULLIF(LTRIM(RTRIM(b.customer_id)), N'')                                    AS customer_id,
        NULLIF(LTRIM(RTRIM(b.customer_age)), N'')                                   AS age_raw,
        TRY_CAST(NULLIF(LTRIM(RTRIM(b.customer_age)), N'') AS DECIMAL(10,2))        AS age_num,
        NULLIF(LTRIM(RTRIM(b.customer_gender)), N'')                                AS customer_gender,
        b.customer_country                                                          AS country_raw,
        CASE
            WHEN c.k IN (N'UNITEDKINGDOM', N'UK', N'GB', N'GBR', N'GREATBRITAIN')        THEN N'United Kingdom'
            WHEN c.k IN (N'UNITEDSTATES', N'US', N'USA', N'UNITEDSTATESOFAMERICA')       THEN N'United States'
            WHEN c.k IN (N'GERMANY', N'DE', N'DEU', N'DEUTSCHLAND')                      THEN N'Germany'
            WHEN c.k IN (N'FRANCE', N'FR', N'FRA')                                       THEN N'France'
            WHEN c.k IN (N'AUSTRALIA', N'AU', N'AUS')                                    THEN N'Australia'
            WHEN c.k IN (N'SPAIN', N'ES', N'ESP')                                        THEN N'Spain'
            WHEN c.k IN (N'ITALY', N'IT', N'ITA')                                        THEN N'Italy'
            WHEN c.k IN (N'NETHERLANDS', N'NL', N'NLD', N'HOLLAND')                      THEN N'Netherlands'
            ELSE NULL
        END                                                                         AS customer_country,
        NULLIF(LTRIM(RTRIM(b.product_id)),   N'')                                   AS product_id,
        NULLIF(LTRIM(RTRIM(b.product_name)), N'')                                   AS product_name,
        b.category                                                                  AS category_raw,
        CASE
            WHEN g.k = N'FOOTWEAR'                    THEN N'Footwear'
            WHEN g.k IN (N'WOMENSWEAR', N'WOMENWEAR') THEN N'Womenswear'
            WHEN g.k IN (N'MENSWEAR',   N'MENWEAR')   THEN N'Menswear'
            WHEN g.k = N'ACTIVEWEAR'                  THEN N'Activewear'
            WHEN g.k = N'ACCESSORIES'                 THEN N'Accessories'
            WHEN g.k = N'BEAUTY'                      THEN N'Beauty'
            ELSE NULL
        END                                                                         AS category,
        NULLIF(LTRIM(RTRIM(b.sub_category)), N'')                                   AS sub_category,    -- trim only
        TRY_CAST(NULLIF(LTRIM(RTRIM(b.unit_price)),   N'') AS DECIMAL(10,2))        AS price_num,
        TRY_CAST(NULLIF(LTRIM(RTRIM(b.quantity)),     N'') AS DECIMAL(10,2))        AS qty_num,
        TRY_CAST(NULLIF(LTRIM(RTRIM(b.discount_pct)), N'') AS DECIMAL(10,2))        AS pct_num,
        COALESCE(NULLIF(LTRIM(RTRIM(b.payment_method)), N''), N'Unknown')           AS payment_method,  -- missing -> Unknown
        NULLIF(LTRIM(RTRIM(b.device)), N'')                                         AS device,
        b.order_status                                                              AS status_raw,
        CASE UPPER(LTRIM(RTRIM(b.order_status)))
            WHEN N'DELIVERED' THEN N'Delivered'
            WHEN N'RETURNED'  THEN N'Returned'
            WHEN N'CANCELLED' THEN N'Cancelled'
            ELSE NULL
        END                                                                         AS order_status,
        NULLIF(LTRIM(RTRIM(b.customer_rating)), N'')                                AS rating_raw,
        TRY_CAST(NULLIF(LTRIM(RTRIM(b.customer_rating)), N'') AS DECIMAL(10,2))     AS rating_num,      -- NULL stays NULL
        b.load_datetime                                                             AS load_datetime,
        b.source_file                                                               AS source_file
    INTO #typed
    FROM bronze.orders_raw AS b
    CROSS APPLY (SELECT UPPER(REPLACE(REPLACE(REPLACE(REPLACE(LTRIM(RTRIM(b.customer_country)),
                       N' ', N''), N'.', N''), N'-', N''), N'''', N'')) AS k) AS c
    CROSS APPLY (SELECT UPPER(REPLACE(REPLACE(REPLACE(REPLACE(LTRIM(RTRIM(b.category)),
                       N' ', N''), N'.', N''), N'-', N''), N'''', N'')) AS k) AS g;

    SELECT @bronze_rows = COUNT(*) FROM #typed;
    IF @bronze_rows = 0
        THROW 50100, N'bronze.orders_raw is empty. Run 01_bronze.sql first.', 1;

    /* ---------- STEP 2 : safety checks (nothing is loaded if one fails) --------- */
    SELECT @bad_required = COUNT(*) FROM #typed
    WHERE order_id IS NULL OR order_date IS NULL OR customer_id IS NULL OR product_id IS NULL
       OR product_name IS NULL OR sub_category IS NULL OR customer_gender IS NULL OR device IS NULL;

    SELECT @bad_numeric = COUNT(*) FROM #typed
    WHERE (age_raw    IS NOT NULL AND (age_num    IS NULL OR age_num    <> FLOOR(age_num)    OR age_num    NOT BETWEEN 0 AND 255))
       OR (rating_raw IS NOT NULL AND (rating_num IS NULL OR rating_num <> FLOOR(rating_num) OR rating_num NOT BETWEEN 0 AND 255))
       OR price_num IS NULL
       OR qty_num   IS NULL OR qty_num <> FLOOR(qty_num) OR qty_num NOT BETWEEN 0 AND 255
       OR pct_num   IS NULL OR pct_num <> FLOOR(pct_num) OR pct_num NOT BETWEEN 0 AND 100;

    SELECT @bad_country  = COUNT(*) FROM #typed WHERE customer_country IS NULL;
    SELECT @bad_category = COUNT(*) FROM #typed WHERE category         IS NULL;
    SELECT @bad_status   = COUNT(*) FROM #typed WHERE order_status     IS NULL;

    -- discount_pct must fall in a documented band: 0 | 10-20 | 25-30 | 40-50
    SELECT @bad_band = COUNT(*) FROM #typed
    WHERE pct_num IS NOT NULL
      AND NOT (pct_num = 0 OR pct_num BETWEEN 10 AND 20 OR pct_num BETWEEN 25 AND 30 OR pct_num BETWEEN 40 AND 50);

    IF @bad_required + @bad_numeric + @bad_country + @bad_category + @bad_status + @bad_band > 0
    BEGIN
        -- show the offending raw values so the mapping can be extended (never guessed)
        SELECT N'country'  AS column_name, country_raw  AS raw_value, COUNT(*) AS rows_affected FROM #typed WHERE customer_country IS NULL GROUP BY country_raw
        UNION ALL
        SELECT N'category',                category_raw,              COUNT(*)                  FROM #typed WHERE category         IS NULL GROUP BY category_raw
        UNION ALL
        SELECT N'order_status',            status_raw,                COUNT(*)                  FROM #typed WHERE order_status     IS NULL GROUP BY status_raw;

        SET @msg = CONCAT(N'Silver load stopped. Required-NULL rows=', @bad_required,
                          N' | numeric/date conversion failures=', @bad_numeric,
                          N' | unmapped countries=', @bad_country,
                          N' | unmapped categories=', @bad_category,
                          N' | unmapped statuses=', @bad_status,
                          N' | discount_pct outside bands=', @bad_band,
                          N'. Silver was NOT changed.');
        THROW 50101, @msg, 1;
    END

    /* ---------- STEP 3 : duplicate report (logical key = order_id + product_id) -- */
    SELECT @distinct_keys = COUNT(*) FROM (SELECT DISTINCT order_id, product_id FROM #typed) AS k;
    SET @dup_by_key = @bronze_rows - @distinct_keys;

    SELECT @dup_exact = @bronze_rows - COUNT(*)
    FROM (SELECT DISTINCT order_id, order_date, customer_id, age_num, customer_gender, customer_country,
                          product_id, product_name, category, sub_category, price_num, qty_num, pct_num,
                          payment_method, device, order_status, rating_num
          FROM #typed) AS d;

    SELECT @age_under_18 = COUNT(*) FROM #typed WHERE age_num < 18;

    PRINT CONCAT(N'Bronze rows = ', @bronze_rows, N' | distinct order_id+product_id = ', @distinct_keys,
                 N' | duplicates by key = ', @dup_by_key, N' | exact duplicate rows = ', @dup_exact,
                 N' | expected duplicates = ', @expected_duplicates);
    IF @dup_by_key <> @expected_duplicates
        PRINT CONCAT(N'WARNING: duplicate count mismatch. Found ', @dup_by_key, N', expected ', @expected_duplicates, N'.');
    IF @dup_by_key <> @dup_exact
        PRINT N'WARNING: some rows share order_id+product_id but differ in other columns (conflicting duplicates). One row per key is kept.';
    IF @age_under_18 > 0
        PRINT CONCAT(N'WARNING: ', @age_under_18, N' rows have customer_age < 18; they get age_group = Unknown (no rule defined for them).');

    /* ---------- STEP 4 : reload Silver atomically ------------------------------- */
    BEGIN TRANSACTION;

        DELETE FROM silver.orders_clean;      -- idempotent: full reload, never appends twice

        INSERT INTO silver.orders_clean
            (order_id, order_date, customer_id, customer_age, customer_gender, customer_country,
             product_id, product_name, category, sub_category, unit_price, quantity, discount_pct,
             payment_method, device, order_status, customer_rating,
             gross_amount, discount_amount, net_amount,
             order_year, order_quarter, order_month, order_day,
             age_group, discount_band, is_discounted, is_returned,
             load_datetime, source_file)
        SELECT
             d.order_id, d.order_date, d.customer_id,
             CAST(d.age_num AS TINYINT),
             d.customer_gender, d.customer_country,
             d.product_id, d.product_name, d.category, d.sub_category,
             d.price_num,
             CAST(d.qty_num AS TINYINT),
             CAST(d.pct_num AS TINYINT),
             d.payment_method, d.device, d.order_status,
             CAST(d.rating_num AS TINYINT),
             a.gross,
             a.disc,
             a.gross - a.disc,
             YEAR(d.order_date), DATEPART(QUARTER, d.order_date), MONTH(d.order_date), DAY(d.order_date),
             CASE WHEN d.age_num BETWEEN 18 AND 24 THEN N'18-24'
                  WHEN d.age_num BETWEEN 25 AND 34 THEN N'25-34'
                  WHEN d.age_num BETWEEN 35 AND 44 THEN N'35-44'
                  WHEN d.age_num >= 45             THEN N'45+'
                  ELSE N'Unknown' END,
             CASE WHEN d.pct_num = 0                THEN N'No discount'
                  WHEN d.pct_num BETWEEN 10 AND 20  THEN N'Low'
                  WHEN d.pct_num BETWEEN 25 AND 30  THEN N'Medium'
                  WHEN d.pct_num BETWEEN 40 AND 50  THEN N'High' END,
             CASE WHEN d.pct_num > 0 THEN 1 ELSE 0 END,
             CASE WHEN d.order_status = N'Returned' THEN 1 ELSE 0 END,
             d.load_datetime, d.source_file
        FROM (SELECT t.order_id, t.order_date, t.customer_id, t.age_num, t.customer_gender, t.customer_country,
                     t.product_id, t.product_name, t.category, t.sub_category, t.price_num, t.qty_num, t.pct_num,
                     t.payment_method, t.device, t.order_status, t.rating_num, t.load_datetime, t.source_file,
                     ROW_NUMBER() OVER (PARTITION BY t.order_id, t.product_id ORDER BY (SELECT NULL)) AS rn
              FROM #typed AS t) AS d
        CROSS APPLY (SELECT CAST(d.price_num * d.qty_num AS DECIMAL(12,2))                      AS gross,
                            CAST(d.price_num * d.qty_num * d.pct_num / 100.0 AS DECIMAL(12,2))  AS disc) AS a
        WHERE d.rn = 1;                       -- keep the first copy of each order line

        SELECT @silver_rows = COUNT(*) FROM silver.orders_clean;

        IF @silver_rows <> @distinct_keys
            THROW 50102, N'silver.orders_clean row count differs from distinct order lines. Transaction rolled back.', 1;

    COMMIT TRANSACTION;

    PRINT CONCAT(N'Silver load OK | bronze rows = ', @bronze_rows, N' | duplicates removed = ', @bronze_rows - @silver_rows,
                 N' | silver rows = ', @silver_rows);

    DROP TABLE #typed;

END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;                                    -- re-raise the original error
END CATCH;
GO


/* =============================================================================
   SECTION 3 - VALIDATION QUERIES (read-only)
   ============================================================================= */

/* V1  Row reconciliation + duplicate count (expected: Bronze 16,796 / duplicates 150) */
SELECT  b.bronze_rows,
        b.bronze_distinct_order_lines,
        b.bronze_rows - b.bronze_distinct_order_lines                    AS duplicates_found_in_bronze,
        150                                                              AS duplicates_expected,
        s.silver_rows,
        b.bronze_rows - s.silver_rows                                    AS rows_removed,
        CASE WHEN b.bronze_rows = 16796
              AND b.bronze_rows - b.bronze_distinct_order_lines = 150
              AND b.bronze_rows - s.silver_rows = 150
             THEN N'PASS' ELSE N'CHECK' END                              AS duplicate_check
FROM   (SELECT COUNT(*) AS bronze_rows,
               COUNT(DISTINCT CONCAT(LTRIM(RTRIM(order_id)), N'|', LTRIM(RTRIM(product_id)))) AS bronze_distinct_order_lines
        FROM bronze.orders_raw) AS b
CROSS JOIN (SELECT COUNT(*) AS silver_rows FROM silver.orders_clean) AS s;

/* V2  Zero duplicate order lines in Silver (expected 0) */
SELECT COUNT(*) - COUNT(DISTINCT CONCAT(order_id, N'|', product_id)) AS duplicate_order_lines_in_silver
FROM   silver.orders_clean;

/* V3  Countries and categories are the official labels (expected: 8 countries, 6 categories, 0 non-official) */
SELECT customer_country, COUNT(*) AS rows_n FROM silver.orders_clean GROUP BY customer_country ORDER BY customer_country;
SELECT category,         COUNT(*) AS rows_n FROM silver.orders_clean GROUP BY category         ORDER BY category;
SELECT
  (SELECT COUNT(*) FROM silver.orders_clean
    WHERE customer_country COLLATE Latin1_General_100_BIN2 NOT IN
          (N'United Kingdom',N'United States',N'Germany',N'France',N'Australia',N'Spain',N'Italy',N'Netherlands')) AS non_official_country_rows,
  (SELECT COUNT(*) FROM silver.orders_clean
    WHERE category COLLATE Latin1_General_100_BIN2 NOT IN
          (N'Footwear',N'Womenswear',N'Menswear',N'Activewear',N'Accessories',N'Beauty'))                        AS non_official_category_rows,
  (SELECT COUNT(*) FROM silver.orders_clean
    WHERE sub_category COLLATE Latin1_General_100_BIN2 <> LTRIM(RTRIM(sub_category)) COLLATE Latin1_General_100_BIN2) AS padded_sub_category_rows;

/* V4  Spelling variants that survived (case-sensitive distinct > case-insensitive distinct = a variant exists; expected equal) */
SELECT
  COUNT(DISTINCT sub_category   COLLATE Latin1_General_100_BIN2) AS sub_category_bin,   COUNT(DISTINCT sub_category)   AS sub_category_ci,
  COUNT(DISTINCT customer_gender COLLATE Latin1_General_100_BIN2) AS gender_bin,        COUNT(DISTINCT customer_gender) AS gender_ci,
  COUNT(DISTINCT device          COLLATE Latin1_General_100_BIN2) AS device_bin,        COUNT(DISTINCT device)          AS device_ci,
  COUNT(DISTINCT payment_method  COLLATE Latin1_General_100_BIN2) AS payment_bin,       COUNT(DISTINCT payment_method)  AS payment_ci
FROM silver.orders_clean;

/* V5  NULL handling: age/rating NULL kept, payment_method has no NULL (blank -> 'Unknown') */
SELECT SUM(CASE WHEN customer_age    IS NULL THEN 1 ELSE 0 END)                       AS customer_age_null_kept,
       SUM(CASE WHEN customer_rating IS NULL THEN 1 ELSE 0 END)                       AS customer_rating_null_kept,
       SUM(CASE WHEN payment_method  IS NULL THEN 1 ELSE 0 END)                       AS payment_method_null_left,   -- must be 0
       SUM(CASE WHEN payment_method  = N'Unknown' THEN 1 ELSE 0 END)                  AS payment_method_unknown,
       SUM(CASE WHEN customer_age IS NULL AND age_group <> N'Unknown' THEN 1 ELSE 0 END) AS null_age_not_unknown_group   -- must be 0
FROM   silver.orders_clean;

/* V6  Data types of the Silver table (compare with the Gold ERD) */
SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION, NUMERIC_SCALE, IS_NULLABLE
FROM   INFORMATION_SCHEMA.COLUMNS
WHERE  TABLE_SCHEMA = N'silver' AND TABLE_NAME = N'orders_clean'
ORDER BY ORDINAL_POSITION;

/* V7  Calculated columns follow the formulas (every count must be 0) */
SELECT SUM(CASE WHEN gross_amount    <> CAST(unit_price * quantity AS DECIMAL(12,2))                      THEN 1 ELSE 0 END) AS bad_gross,
       SUM(CASE WHEN discount_amount <> CAST(unit_price * quantity * discount_pct / 100.0 AS DECIMAL(12,2)) THEN 1 ELSE 0 END) AS bad_discount,
       SUM(CASE WHEN net_amount      <> gross_amount - discount_amount                                    THEN 1 ELSE 0 END) AS bad_net,
       SUM(CASE WHEN order_year <> YEAR(order_date) OR order_quarter <> DATEPART(QUARTER, order_date)
                  OR order_month <> MONTH(order_date) OR order_day <> DAY(order_date)                      THEN 1 ELSE 0 END) AS bad_date_parts,
       SUM(CASE WHEN is_returned   <> CASE WHEN order_status = N'Returned' THEN 1 ELSE 0 END               THEN 1 ELSE 0 END) AS bad_is_returned,
       SUM(CASE WHEN is_discounted <> CASE WHEN discount_pct > 0 THEN 1 ELSE 0 END                         THEN 1 ELSE 0 END) AS bad_is_discounted
FROM   silver.orders_clean;

/* V8  Band / group distribution + order_status values (Silver baseline for Gold) */
SELECT discount_band, COUNT(*) AS rows_n, MIN(discount_pct) AS min_pct, MAX(discount_pct) AS max_pct FROM silver.orders_clean GROUP BY discount_band ORDER BY MIN(discount_pct);
SELECT age_group,     COUNT(*) AS rows_n, MIN(customer_age) AS min_age, MAX(customer_age) AS max_age FROM silver.orders_clean GROUP BY age_group ORDER BY MIN(customer_age);
SELECT order_status,  COUNT(*) AS rows_n FROM silver.orders_clean GROUP BY order_status ORDER BY order_status;

/* V9  Financial baseline for Gold reconciliation: revenue KPIs use Delivered lines only */
SELECT SUM(gross_amount)    AS delivered_gross_sales,
       SUM(discount_amount) AS delivered_discount_amount,
       SUM(net_amount)      AS delivered_net_revenue,
       SUM(quantity)        AS delivered_units
FROM   silver.orders_clean
WHERE  order_status = N'Delivered';

/* V10 Dataset overview (Bronze profiling: 9,635 orders | 3,000 customers | 144 products | 2024-01-01 -> 2025-12-31) */
SELECT COUNT(*)                    AS total_rows,
       COUNT(DISTINCT order_id)    AS distinct_orders,
       COUNT(DISTINCT customer_id) AS distinct_customers,
       COUNT(DISTINCT product_id)  AS distinct_products,
       MIN(order_date)             AS min_order_date,
       MAX(order_date)             AS max_order_date
FROM   silver.orders_clean;

/* V11 Audit columns preserved from Bronze (expected: 0 NULLs, one source file) */
SELECT SUM(CASE WHEN load_datetime IS NULL THEN 1 ELSE 0 END) AS null_load_datetime,
       SUM(CASE WHEN source_file   IS NULL THEN 1 ELSE 0 END) AS null_source_file,
       COUNT(DISTINCT source_file)                            AS distinct_source_files,
       MIN(load_datetime)                                     AS bronze_load_datetime,
       MAX(silver_load_datetime)                              AS last_silver_load
FROM   silver.orders_clean;
GO
