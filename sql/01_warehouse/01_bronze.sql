
/* =============================================================================
   SECTION 1 - DATABASE
   ============================================================================= */
IF DB_ID(N'ASOS_DWH') IS NULL
BEGIN
    CREATE DATABASE ASOS_DWH;
END
GO

USE ASOS_DWH;
GO


/* =============================================================================
   SECTION 2 - MEDALLION SCHEMAS  (bronze / silver / gold)
   CREATE SCHEMA must be the only statement in its batch, hence EXEC().
   ============================================================================= */
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'bronze') EXEC (N'CREATE SCHEMA bronze AUTHORIZATION dbo;');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'silver') EXEC (N'CREATE SCHEMA silver AUTHORIZATION dbo;');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'gold')   EXEC (N'CREATE SCHEMA gold   AUTHORIZATION dbo;');
GO


/* =============================================================================
   SECTION 3 - TABLES
   Column order = CSV header order.
   Every source column is NVARCHAR(255): wide enough that nothing is truncated
   (longest value in the file is 22 chars) and any unexpected longer value makes the
   load FAIL loudly instead of being silently cut.
   Empty CSV fields are loaded as NULL by BULK INSERT (KEEPNULLS).  A "blank" in
   this layer therefore means NULL.  Silver should still test
   NULLIF(LTRIM(RTRIM(col)), N'') to be safe.
   PostgreSQL note: NVARCHAR(255) -> VARCHAR(255) / TEXT;
                    DATETIME2(3) DEFAULT SYSDATETIME() -> TIMESTAMP DEFAULT now();
                    BULK INSERT -> COPY bronze.stg_orders_csv FROM '<path>' WITH (FORMAT csv, HEADER true);
   ============================================================================= */

/* 3.1  Staging table - landing zone for the CSV, exact copy of the 17 source columns */
IF OBJECT_ID(N'bronze.stg_orders_csv', N'U') IS NULL
BEGIN
    CREATE TABLE bronze.stg_orders_csv
    (
        order_id          NVARCHAR(255) NULL, 
        order_date        NVARCHAR(255) NULL,
        customer_id       NVARCHAR(255) NULL,
        customer_age      NVARCHAR(255) NULL,
        customer_gender   NVARCHAR(255) NULL,
        customer_country  NVARCHAR(255) NULL,
        product_id        NVARCHAR(255) NULL,
        product_name      NVARCHAR(255) NULL,
        category          NVARCHAR(255) NULL,
        sub_category      NVARCHAR(255) NULL,
        unit_price        NVARCHAR(255) NULL,
        quantity          NVARCHAR(255) NULL,
        discount_pct      NVARCHAR(255) NULL,
        payment_method    NVARCHAR(255) NULL,
        device            NVARCHAR(255) NULL,
        order_status      NVARCHAR(255) NULL,
        customer_rating   NVARCHAR(255) NULL
    );
END
GO

/* 3.2  Bronze table - 17 raw source columns (all text) + 2 audit columns */
IF OBJECT_ID(N'bronze.orders_raw', N'U') IS NULL
BEGIN
    CREATE TABLE bronze.orders_raw
    (
        -- ---- source columns (RAW, text only, no constraints, no keys) ----
        order_id          NVARCHAR(255) NULL,
        order_date        NVARCHAR(255) NULL,
        customer_id       NVARCHAR(255) NULL,
        customer_age      NVARCHAR(255) NULL,
        customer_gender   NVARCHAR(255) NULL,
        customer_country  NVARCHAR(255) NULL,
        product_id        NVARCHAR(255) NULL,
        product_name      NVARCHAR(255) NULL,
        category          NVARCHAR(255) NULL,
        sub_category      NVARCHAR(255) NULL,
        unit_price        NVARCHAR(255) NULL,
        quantity          NVARCHAR(255) NULL,
        discount_pct      NVARCHAR(255) NULL,
        payment_method    NVARCHAR(255) NULL,
        device            NVARCHAR(255) NULL,
        order_status      NVARCHAR(255) NULL,
        customer_rating   NVARCHAR(255) NULL,

        -- ---- mandatory audit columns ----
        load_datetime     DATETIME2(3)  NOT NULL
                          CONSTRAINT DF_orders_raw_load_datetime DEFAULT (SYSDATETIME()),
        source_file       NVARCHAR(260) NOT NULL
    );
    -- Deliberately NO primary key / unique constraint: the source contains exact
    -- duplicate rows (see Profiling_Report.md) and Bronze must keep them.
END
GO


/* =============================================================================
   SECTION 4 - IDEMPOTENT LOAD
   STEP 0 : guard - staging table must have the 17 text columns
   STEP A : staging = reuse rows already there (wizard)  OR  BULK INSERT from the CSV
   STEP B : replace this file's rows in bronze      -> one transaction, auto-rollback
   STEP C : verify counts; fail (and roll back) on any mismatch
   Everything is in ONE batch so the variables stay in scope.
   ============================================================================= */
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @file_path          NVARCHAR(500) = N'C:\data\Data_Raw_ASOS_Style_Orders.csv';  -- <== only used when staging is empty / forced (server-side path)
DECLARE @source_file        NVARCHAR(260) = N'Data_Raw_ASOS_Style_Orders.csv';          -- value stored in audit column
DECLARE @expected_rows      INT           = 16796;                                       -- data rows in CSV, header excluded (set NULL to skip this check)
DECLARE @force_bulk_insert  BIT           = 0;                                           -- 1 = ignore existing staging rows and reload from @file_path

DECLARE @load_ts        DATETIME2(3)  = SYSDATETIME();   -- one timestamp for the whole load
DECLARE @stg_rows       INT;
DECLARE @raw_rows       INT;
DECLARE @stg_cols       INT;
DECLARE @stg_bad_cols   INT;
DECLARE @sql            NVARCHAR(MAX);

-- ---------------------------- STEP 0 : staging structure guard --------------
SELECT @stg_cols     = COUNT(*),
       @stg_bad_cols = SUM(CASE WHEN DATA_TYPE NOT IN (N'nvarchar', N'varchar') THEN 1 ELSE 0 END)
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = N'bronze' AND TABLE_NAME = N'stg_orders_csv';

IF @stg_cols <> 17 OR @stg_bad_cols > 0
    THROW 50004, N'bronze.stg_orders_csv must have exactly 17 text (NVARCHAR) columns - re-create it (DROP TABLE bronze.stg_orders_csv; then re-run SECTION 3 or the wizard with all columns NVARCHAR(255)).', 1;

-- ---------------------------- STEP A : staging ------------------------------
SELECT @stg_rows = COUNT(*) FROM bronze.stg_orders_csv;

IF @stg_rows > 0 AND @force_bulk_insert = 0
BEGIN
    PRINT CONCAT(N'Staging already holds ', @stg_rows, N' rows (wizard / previous load) - BULK INSERT skipped.');
END
ELSE
BEGIN
    PRINT N'Staging is empty (or forced) - running BULK INSERT from @file_path.';
    TRUNCATE TABLE bronze.stg_orders_csv;

    SET @sql = N'BULK INSERT bronze.stg_orders_csv
FROM ''' + REPLACE(@file_path, N'''', N'''''') + N'''
WITH (
      FORMAT          = ''CSV'',      -- SQL Server 2017+ ; for older versions drop FORMAT and use FIELDTERMINATOR/ROWTERMINATOR only
      FIRSTROW        = 2,            -- skip header line
      FIELDTERMINATOR = '','',
      ROWTERMINATOR   = ''0x0a'',     -- file uses LF (Unix) line endings. If you re-save it from Excel/Notepad as CRLF use ''0x0d0a''
      CODEPAGE        = ''65001'',    -- UTF-8
      KEEPNULLS,                      -- empty field -> NULL (no defaults applied)
      TABLOCK
);';
    EXEC sys.sp_executesql @sql;

    SELECT @stg_rows = COUNT(*) FROM bronze.stg_orders_csv;
END

IF @expected_rows IS NOT NULL AND @stg_rows <> @expected_rows
    THROW 50001, N'Staging row count differs from the expected CSV row count (16,796). Bronze was NOT touched. If staging holds a partial/old load, TRUNCATE it or set @force_bulk_insert = 1.', 1;

-- ---------------------------- STEP B : bronze (atomic) ----------------------
BEGIN TRANSACTION;

    -- idempotency: remove any previous load of THIS file, then insert it again
    DELETE FROM bronze.orders_raw WHERE source_file = @source_file;

    INSERT INTO bronze.orders_raw
        (order_id, order_date, customer_id, customer_age, customer_gender, customer_country,
         product_id, product_name, category, sub_category, unit_price, quantity, discount_pct,
         payment_method, device, order_status, customer_rating,
         load_datetime, source_file)
    SELECT
         order_id, order_date, customer_id, customer_age, customer_gender, customer_country,
         product_id, product_name, category, sub_category, unit_price, quantity, discount_pct,
         payment_method, device, order_status, customer_rating,
         @load_ts, @source_file
    FROM bronze.stg_orders_csv;            -- straight copy: no WHERE, no DISTINCT, no TRIM, no CAST

    -- ---------------------------- STEP C : reconcile ------------------------
    SELECT @raw_rows = COUNT(*) FROM bronze.orders_raw WHERE source_file = @source_file;

    IF @raw_rows <> @stg_rows
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50002, N'bronze.orders_raw row count differs from staging. Transaction rolled back.', 1;
    END

COMMIT TRANSACTION;

PRINT CONCAT(N'Load OK  | staging rows = ', @stg_rows, N' | bronze rows = ', @raw_rows,
             N' | expected = ', COALESCE(CAST(@expected_rows AS NVARCHAR(20)), N'n/a'),
             N' | load_datetime = ', CONVERT(NVARCHAR(30), @load_ts, 121));
GO


/* =============================================================================
   SECTION 5 - VERIFICATION  (Definition of Done: Bronze rows = CSV rows = 16,796)
   ============================================================================= */

/* 5.1  Row-count reconciliation: CSV (via staging) vs bronze.orders_raw vs expected */
SELECT
      (SELECT COUNT(*) FROM bronze.stg_orders_csv)                                          AS staging_rows_from_csv,
      (SELECT COUNT(*) FROM bronze.orders_raw)                                              AS bronze_rows,
      16796                                                                                 AS expected_csv_data_rows,
      CASE WHEN (SELECT COUNT(*) FROM bronze.stg_orders_csv) = (SELECT COUNT(*) FROM bronze.orders_raw)
            AND (SELECT COUNT(*) FROM bronze.orders_raw) = 16796
           THEN N'PASS' ELSE N'FAIL' END                                                    AS row_count_check;

/* 5.2  Audit columns populated, single source file, single load timestamp */
SELECT
      SUM(CASE WHEN load_datetime IS NULL THEN 1 ELSE 0 END)   AS null_load_datetime,
      SUM(CASE WHEN source_file   IS NULL THEN 1 ELSE 0 END)   AS null_source_file,
      COUNT(DISTINCT source_file)                              AS distinct_source_files,
      MIN(load_datetime)                                       AS first_load_datetime,
      MAX(load_datetime)                                       AS last_load_datetime
FROM bronze.orders_raw;

/* 5.3  "No cleaning happened" guard: these raw anomalies MUST still be present.
        Expected: 150 / 666 / 511 / 264 / 504 / 169
        (BIN2 collation + '|' sentinel make comparisons case- and trailing-space-sensitive;
         default SQL Server collations would hide exactly the variants we need to see.)   */
SELECT
  (SELECT COUNT(*) - COUNT(DISTINCT CONCAT(order_id,N'|',product_id)) FROM bronze.orders_raw)                           AS dup_order_lines_extra_copies,   -- 150
  (SELECT COUNT(*) FROM bronze.orders_raw
     WHERE (customer_country + N'|') COLLATE Latin1_General_100_BIN2 NOT IN
           (N'United Kingdom|',N'United States|',N'Germany|',N'France|',N'Australia|',N'Spain|',N'Italy|',N'Netherlands|')) AS non_canonical_country_rows,   -- 666
  (SELECT COUNT(*) FROM bronze.orders_raw
     WHERE (category + N'|') COLLATE Latin1_General_100_BIN2 NOT IN
           (N'Footwear|',N'Womenswear|',N'Menswear|',N'Activewear|',N'Accessories|',N'Beauty|'))                          AS non_canonical_category_rows,  -- 511
  (SELECT COUNT(*) FROM bronze.orders_raw
     WHERE (sub_category + N'|') COLLATE Latin1_General_100_BIN2 <> (LTRIM(RTRIM(sub_category)) + N'|') COLLATE Latin1_General_100_BIN2) AS padded_sub_category_rows,  -- 264
  (SELECT COUNT(*) FROM bronze.orders_raw WHERE customer_age    IS NULL OR LTRIM(RTRIM(customer_age))    = N'')       AS blank_customer_age_rows,        -- 504
  (SELECT COUNT(*) FROM bronze.orders_raw WHERE payment_method  IS NULL OR LTRIM(RTRIM(payment_method))  = N'')       AS blank_payment_method_rows;      -- 169
GO


/* =============================================================================
   SECTION 6 - OPTIONAL: PROFILING REPRODUCIBILITY QUERIES  (read-only)
   M2 can re-run these against bronze.orders_raw to confirm every number in
   Profiling_Report.md.  Nothing here modifies data.
   ============================================================================= */

/* 6.1  Dataset overview                                   -> 16,796 | 9,635 | 3,000 | 144 | 2024-01-01 | 2025-12-31 */
SELECT COUNT(*)                         AS total_rows,
       COUNT(DISTINCT order_id)         AS distinct_orders,
       COUNT(DISTINCT customer_id)      AS distinct_customers,
       COUNT(DISTINCT product_id)       AS distinct_products,
       MIN(order_date)                  AS min_order_date,      -- ISO yyyy-mm-dd text sorts correctly
       MAX(order_date)                  AS max_order_date
FROM bronze.orders_raw;

/* 6.2  Missing / blank count per column
        -> customer_age 504 | payment_method 169 | customer_rating 9,987 | all others 0 */
SELECT
  SUM(CASE WHEN order_id         IS NULL OR LTRIM(RTRIM(order_id))         = N'' THEN 1 ELSE 0 END) AS order_id,
  SUM(CASE WHEN order_date       IS NULL OR LTRIM(RTRIM(order_date))       = N'' THEN 1 ELSE 0 END) AS order_date,
  SUM(CASE WHEN customer_id      IS NULL OR LTRIM(RTRIM(customer_id))      = N'' THEN 1 ELSE 0 END) AS customer_id,
  SUM(CASE WHEN customer_age     IS NULL OR LTRIM(RTRIM(customer_age))     = N'' THEN 1 ELSE 0 END) AS customer_age,
  SUM(CASE WHEN customer_gender  IS NULL OR LTRIM(RTRIM(customer_gender))  = N'' THEN 1 ELSE 0 END) AS customer_gender,
  SUM(CASE WHEN customer_country IS NULL OR LTRIM(RTRIM(customer_country)) = N'' THEN 1 ELSE 0 END) AS customer_country,
  SUM(CASE WHEN product_id       IS NULL OR LTRIM(RTRIM(product_id))       = N'' THEN 1 ELSE 0 END) AS product_id,
  SUM(CASE WHEN product_name     IS NULL OR LTRIM(RTRIM(product_name))     = N'' THEN 1 ELSE 0 END) AS product_name,
  SUM(CASE WHEN category         IS NULL OR LTRIM(RTRIM(category))         = N'' THEN 1 ELSE 0 END) AS category,
  SUM(CASE WHEN sub_category     IS NULL OR LTRIM(RTRIM(sub_category))     = N'' THEN 1 ELSE 0 END) AS sub_category,
  SUM(CASE WHEN unit_price       IS NULL OR LTRIM(RTRIM(unit_price))       = N'' THEN 1 ELSE 0 END) AS unit_price,
  SUM(CASE WHEN quantity         IS NULL OR LTRIM(RTRIM(quantity))         = N'' THEN 1 ELSE 0 END) AS quantity,
  SUM(CASE WHEN discount_pct     IS NULL OR LTRIM(RTRIM(discount_pct))     = N'' THEN 1 ELSE 0 END) AS discount_pct,
  SUM(CASE WHEN payment_method   IS NULL OR LTRIM(RTRIM(payment_method))   = N'' THEN 1 ELSE 0 END) AS payment_method,
  SUM(CASE WHEN device           IS NULL OR LTRIM(RTRIM(device))           = N'' THEN 1 ELSE 0 END) AS device,
  SUM(CASE WHEN order_status     IS NULL OR LTRIM(RTRIM(order_status))     = N'' THEN 1 ELSE 0 END) AS order_status,
  SUM(CASE WHEN customer_rating  IS NULL OR LTRIM(RTRIM(customer_rating))  = N'' THEN 1 ELSE 0 END) AS customer_rating
FROM bronze.orders_raw;

/* 6.3  Exact full-row duplicates: surplus copies and rows involved   -> 150 | 300 */
WITH numbered AS (
    SELECT COUNT(*) OVER (PARTITION BY order_id, order_date, customer_id, customer_age, customer_gender,
                                       customer_country, product_id, product_name, category, sub_category,
                                       unit_price, quantity, discount_pct, payment_method, device,
                                       order_status, customer_rating)                          AS grp_size,
           ROW_NUMBER() OVER (PARTITION BY order_id, order_date, customer_id, customer_age, customer_gender,
                                       customer_country, product_id, product_name, category, sub_category,
                                       unit_price, quantity, discount_pct, payment_method, device,
                                       order_status, customer_rating
                              ORDER BY (SELECT NULL))                                          AS rn
    FROM bronze.orders_raw)
SELECT SUM(CASE WHEN rn > 1      THEN 1 ELSE 0 END) AS surplus_duplicate_rows,   -- 150
       SUM(CASE WHEN grp_size > 1 THEN 1 ELSE 0 END) AS rows_in_duplicate_groups -- 300
FROM numbered;

/* 6.4  Distinct raw labels incl. case / whitespace variants (BIN2 + sentinel)
        customer_country -> 24 labels ; category -> 24 labels ; sub_category -> 36 labels            */
SELECT N'customer_country' AS col, (customer_country + N'|') COLLATE Latin1_General_100_BIN2 AS raw_value, COUNT(*) AS n
FROM bronze.orders_raw GROUP BY (customer_country + N'|') COLLATE Latin1_General_100_BIN2
UNION ALL
SELECT N'category',        (category + N'|')        COLLATE Latin1_General_100_BIN2, COUNT(*)
FROM bronze.orders_raw GROUP BY (category + N'|')        COLLATE Latin1_General_100_BIN2
UNION ALL
SELECT N'sub_category',    (sub_category + N'|')    COLLATE Latin1_General_100_BIN2, COUNT(*)
FROM bronze.orders_raw GROUP BY (sub_category + N'|')    COLLATE Latin1_General_100_BIN2
ORDER BY col, n DESC;      -- the trailing '|' marks where each raw value really ends
GO
