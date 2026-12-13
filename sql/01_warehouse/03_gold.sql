/* =============================================================================
   BIDM Project - ASOS-Style Orders Data Warehouse
   File        : 03_gold.sql
   Milestone   : M3 - Gold Layer (Star Schema)
   Hand-off to : M7, M8 (OLAP SQL), M9-M12 (Power BI + Streamlit dashboards), M4-M6 (EDA/ML)
   Dialect     : T-SQL (SQL Server 2017+)
   Source      : ASOS_DWH.silver.orders_clean   (read-only - never modified here)
   Target      : ASOS_DWH.gold.*                (rebuilt from scratch on every run)
   ---------------------------------------------------------------------------
   STAR SCHEMA
     gold.fact_sales            grain = ONE ORDER LINE (order_id + product)
       -> gold.dim_date           (date_key  = yyyymmdd, 2024-01-01 .. 2025-12-31)
       -> gold.dim_customer       (customer_key)  gender, country, customer_age, age_group
                                                   (one row per customer + age as it appears on the line)
       -> gold.dim_product        (product_key)   hierarchy: category > sub_category > product
       -> gold.dim_payment        (payment_key)
       -> gold.dim_device         (device_key)
     order_status is stored as a column of the fact table (no own dimension).

   HOW TO RUN
     Run 01_bronze.sql, then 02_silver.sql (Silver must hold the de-duplicated lines),
     then run this whole file.  It drops and recreates the gold tables, so it is
     safe to run again and again.

   BUSINESS RULES (file 01)
     - Revenue KPIs (Gross, Discount, Net, Units, Orders, AOV ...) use Delivered lines ONLY.
     - Return Rate = Returned / (Delivered + Returned); Cancelled is excluded.
     - ALL statuses are kept in the fact table - dashboards filter on fact_sales.order_status.
     - Orders / customers are DISTINCT counts, never row counts.
     - customer_age / age_group live in dim_customer exactly as they appear on the order lines
       (NULL stays NULL, age_group = 'Unknown'), as in Silver. For a customer whose age is known
       on some lines and NULL on others, dim_customer therefore holds TWO rows (known age + NULL).
       Count customers with customer_id (DISTINCT), never with customer_key. Ages are never copied from one line of a customer to another.
   ============================================================================= */

USE ASOS_DWH;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'gold')
    EXEC (N'CREATE SCHEMA gold AUTHORIZATION dbo;');
GO


/* =============================================================================
   SECTION 1 - TABLES  (drop in dependency order, then create)
   ============================================================================= */
IF OBJECT_ID(N'gold.fact_sales',         N'U') IS NOT NULL DROP TABLE gold.fact_sales;
IF OBJECT_ID(N'gold.dim_date',           N'U') IS NOT NULL DROP TABLE gold.dim_date;
IF OBJECT_ID(N'gold.dim_customer',       N'U') IS NOT NULL DROP TABLE gold.dim_customer;
IF OBJECT_ID(N'gold.dim_product',        N'U') IS NOT NULL DROP TABLE gold.dim_product;
IF OBJECT_ID(N'gold.dim_payment',        N'U') IS NOT NULL DROP TABLE gold.dim_payment;
IF OBJECT_ID(N'gold.dim_device',         N'U') IS NOT NULL DROP TABLE gold.dim_device;
GO

/* 1.1  dim_date  - hierarchy: year > quarter > month > day */
CREATE TABLE gold.dim_date
(
    date_key        INT          NOT NULL CONSTRAINT PK_dim_date PRIMARY KEY,   -- yyyymmdd
    full_date       DATE         NOT NULL CONSTRAINT UQ_dim_date_full_date UNIQUE,
    order_year      INT          NOT NULL,
    order_quarter   INT          NOT NULL,
    quarter_name    VARCHAR(2)   NOT NULL,        -- Q1..Q4
    order_month     INT          NOT NULL,
    month_name      VARCHAR(10)  NOT NULL,
    year_month      CHAR(7)      NOT NULL,        -- yyyy-mm (sorts correctly)
    order_day       INT          NOT NULL,        -- day of month
    day_of_week_no  INT          NOT NULL,        -- 1 = Monday .. 7 = Sunday
    day_name        VARCHAR(10)  NOT NULL,
    is_weekend      BIT          NOT NULL
);
GO

/* 1.2 dim_customer - exactly one row per customer_id.
        customer_age is MAX(customer_age) across the customer's Silver rows.
        age_group is derived from that selected age; all-NULL ages remain NULL / Unknown. */
CREATE TABLE gold.dim_customer
(
    customer_key     INT         IDENTITY(1,1) NOT NULL CONSTRAINT PK_dim_customer PRIMARY KEY,
    customer_id      VARCHAR(10) NOT NULL,
    customer_gender  VARCHAR(10) NOT NULL,
    customer_country VARCHAR(30) NOT NULL,
    customer_age     TINYINT     NULL,            -- NULL kept on purpose (no imputation)
    age_group        VARCHAR(10) NOT NULL
                     CONSTRAINT CK_dim_customer_age_group CHECK (age_group IN ('18-24','25-34','35-44','45+','Unknown')),
    CONSTRAINT UQ_dim_customer_id UNIQUE (customer_id)
);
GO

/* 1.3  dim_product - hierarchy: category > sub_category > product */
CREATE TABLE gold.dim_product
(
    product_key   INT          IDENTITY(1,1) NOT NULL CONSTRAINT PK_dim_product PRIMARY KEY,
    product_id    VARCHAR(10)  NOT NULL CONSTRAINT UQ_dim_product_id UNIQUE,
    product_name  NVARCHAR(60) NOT NULL,
    category      VARCHAR(30)  NOT NULL,
    sub_category  VARCHAR(30)  NOT NULL
);
GO

/* 1.4  payment and device (they change from order to order, so they are not in dim_customer) */
CREATE TABLE gold.dim_payment
(
    payment_key    INT         IDENTITY(1,1) NOT NULL CONSTRAINT PK_dim_payment PRIMARY KEY,
    payment_method VARCHAR(30) NOT NULL CONSTRAINT UQ_dim_payment UNIQUE     -- incl. 'Unknown'
);

CREATE TABLE gold.dim_device
(
    device_key INT         IDENTITY(1,1) NOT NULL CONSTRAINT PK_dim_device PRIMARY KEY,
    device     VARCHAR(20) NOT NULL CONSTRAINT UQ_dim_device UNIQUE
);
GO

/* 1.5  fact_sales - one row per order line */
CREATE TABLE gold.fact_sales
(
    sales_key          BIGINT        IDENTITY(1,1) NOT NULL CONSTRAINT PK_fact_sales PRIMARY KEY,

    -- degenerate dimension
    order_id           VARCHAR(12)   NOT NULL,

    -- foreign keys to the dimensions
    date_key           INT           NOT NULL CONSTRAINT FK_fact_date     FOREIGN KEY REFERENCES gold.dim_date(date_key),
    customer_key       INT           NOT NULL CONSTRAINT FK_fact_customer FOREIGN KEY REFERENCES gold.dim_customer(customer_key),
    product_key        INT           NOT NULL CONSTRAINT FK_fact_product  FOREIGN KEY REFERENCES gold.dim_product(product_key),
    payment_key        INT           NOT NULL CONSTRAINT FK_fact_payment  FOREIGN KEY REFERENCES gold.dim_payment(payment_key),
    device_key         INT           NOT NULL CONSTRAINT FK_fact_device   FOREIGN KEY REFERENCES gold.dim_device(device_key),

    -- measures
    unit_price         DECIMAL(10,2) NOT NULL,
    quantity           TINYINT       NOT NULL,
    discount_pct       TINYINT       NOT NULL,
    gross_amount       DECIMAL(12,2) NOT NULL,
    discount_amount    DECIMAL(12,2) NOT NULL,
    net_amount         DECIMAL(12,2) NOT NULL,
    customer_rating    TINYINT       NULL,            -- NULL is normal (no review)

    -- line attributes / flags
    order_status       VARCHAR(15)   NOT NULL
                       CONSTRAINT CK_fact_order_status CHECK (order_status IN ('Delivered','Returned','Cancelled')),
    discount_band      VARCHAR(20)   NOT NULL,        -- No discount | Low | Medium | High
    is_discounted      BIT           NOT NULL,
    is_returned        BIT           NOT NULL,        -- classification target

    -- audit
    load_datetime      DATETIME2(3)  NOT NULL,        -- from Bronze
    gold_load_datetime DATETIME2(3)  NOT NULL CONSTRAINT DF_fact_sales_gold_load DEFAULT (SYSDATETIME()),

    -- the grain: one row per order line (order + product) - duplicates are impossible
    CONSTRAINT UQ_fact_sales_grain UNIQUE (order_id, product_key)
);
GO

CREATE INDEX IX_fact_sales_date     ON gold.fact_sales (date_key);
CREATE INDEX IX_fact_sales_customer ON gold.fact_sales (customer_key);
CREATE INDEX IX_fact_sales_product  ON gold.fact_sales (product_key);
CREATE INDEX IX_fact_sales_status   ON gold.fact_sales (order_status);
GO


/* =============================================================================
   SECTION 2 - LOAD  (one batch, one transaction; stops with a clear error)
   ============================================================================= */
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @date_start   DATE = '2024-01-01';
DECLARE @date_end     DATE = '2025-12-31';
DECLARE @silver_rows  INT;
DECLARE @bad_cust     INT;
DECLARE @bad_prod     INT;
DECLARE @mixed_age    INT;
DECLARE @dates_out    INT;
DECLARE @fact_rows    INT;
DECLARE @msg          NVARCHAR(1000);

BEGIN TRY

    /* ---------- STEP 1 : safety checks on Silver ------------------------------- */
    SELECT @silver_rows = COUNT(*) FROM silver.orders_clean;
    IF @silver_rows = 0
        THROW 50200, N'silver.orders_clean is empty. Run 01_bronze.sql and 02_silver.sql first.', 1;

    -- customer gender / country must be constant per customer (file 03)
    SELECT @bad_cust = COUNT(*) FROM
        (SELECT customer_id FROM silver.orders_clean GROUP BY customer_id
         HAVING COUNT(DISTINCT customer_gender) > 1 OR COUNT(DISTINCT customer_country) > 1) AS x;

    -- product name / category / sub_category must be constant per product
    SELECT @bad_prod = COUNT(*) FROM
        (SELECT product_id FROM silver.orders_clean GROUP BY product_id
         HAVING COUNT(DISTINCT product_name) > 1 OR COUNT(DISTINCT category) > 1 OR COUNT(DISTINCT sub_category) > 1) AS x;

    -- every order date must be inside the date dimension range
    SELECT @dates_out = COUNT(*) FROM silver.orders_clean
    WHERE order_date < @date_start OR order_date > @date_end;

    IF @bad_cust + @bad_prod + @dates_out > 0
    BEGIN
        SET @msg = CONCAT(N'Gold load stopped. Customers with conflicting gender/country=', @bad_cust,
                          N' | products with conflicting name/category/sub_category=', @bad_prod,
                          N' | order dates outside ', CONVERT(NVARCHAR(10), @date_start, 23), N'..',
                          CONVERT(NVARCHAR(10), @date_end, 23), N'=', @dates_out,
                          N'. Gold was NOT loaded - fix Silver or the rule, do not guess.');
        THROW 50201, @msg, 1;
    END

    -- information only: mixed known/NULL ages are consolidated using MAX(customer_age)
    SELECT @mixed_age = COUNT(*) FROM
        (SELECT customer_id FROM silver.orders_clean GROUP BY customer_id
         HAVING COUNT(customer_age) > 0 AND COUNT(customer_age) < COUNT(*)) AS x;
    IF @mixed_age > 0
        PRINT CONCAT(N'INFO: ', @mixed_age,
                     N' customers have mixed known/NULL ages. Gold keeps one row per customer using MAX(customer_age).');

    /* ---------- STEP 2 : load dimensions + fact (atomic) ------------------------ */
    BEGIN TRANSACTION;

        -- dim_date : every calendar day in the analysis window (731 days)
        ;WITH n AS
        (
            SELECT 0 AS i
            UNION ALL
            SELECT i + 1 FROM n WHERE i < DATEDIFF(DAY, @date_start, @date_end)
        )
        INSERT INTO gold.dim_date
            (date_key, full_date, order_year, order_quarter, quarter_name, order_month, month_name,
             year_month, order_day, day_of_week_no, day_name, is_weekend)
        SELECT CONVERT(INT, CONVERT(CHAR(8), x.d, 112)),
               x.d,
               YEAR(x.d),
               DATEPART(QUARTER, x.d),
               CONCAT('Q', DATEPART(QUARTER, x.d)),
               MONTH(x.d),
               CHOOSE(MONTH(x.d), 'January','February','March','April','May','June',
                                  'July','August','September','October','November','December'),
               CONVERT(CHAR(7), x.d, 23),
               DAY(x.d),
               (DATEDIFF(DAY, '19000101', x.d) % 7) + 1,                     -- 1900-01-01 was a Monday
               CHOOSE((DATEDIFF(DAY, '19000101', x.d) % 7) + 1,
                      'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'),
               CASE WHEN DATEDIFF(DAY, '19000101', x.d) % 7 IN (5, 6) THEN 1 ELSE 0 END
        FROM n
        CROSS APPLY (SELECT DATEADD(DAY, n.i, @date_start) AS d) AS x
        OPTION (MAXRECURSION 1000);

        -- dim_customer: exactly one row per customer_id; use the maximum available age.
        INSERT INTO gold.dim_customer
            (customer_id, customer_gender, customer_country, customer_age, age_group)
        SELECT c.customer_id,
               MAX(c.customer_gender) AS customer_gender,
               MAX(c.customer_country) AS customer_country,
               MAX(c.customer_age) AS customer_age,
               CASE
                   WHEN MAX(c.customer_age) IS NULL THEN 'Unknown'
                   WHEN MAX(c.customer_age) BETWEEN 18 AND 24 THEN '18-24'
                   WHEN MAX(c.customer_age) BETWEEN 25 AND 34 THEN '25-34'
                   WHEN MAX(c.customer_age) BETWEEN 35 AND 44 THEN '35-44'
                   WHEN MAX(c.customer_age) >= 45 THEN '45+'
                   ELSE 'Unknown'
               END AS age_group
        FROM silver.orders_clean AS c
        GROUP BY c.customer_id
        ORDER BY c.customer_id;

        -- dim_product
        INSERT INTO gold.dim_product (product_id, product_name, category, sub_category)
        SELECT p.product_id, p.product_name, p.category, p.sub_category
        FROM (SELECT product_id,
                     MAX(product_name) AS product_name,
                     MAX(category)     AS category,
                     MAX(sub_category) AS sub_category
              FROM silver.orders_clean
              GROUP BY product_id) AS p
        ORDER BY p.product_id;

        -- dim_payment, dim_device
        INSERT INTO gold.dim_payment (payment_method)
        SELECT DISTINCT payment_method FROM silver.orders_clean ORDER BY payment_method;

        INSERT INTO gold.dim_device (device)
        SELECT DISTINCT device FROM silver.orders_clean ORDER BY device;

        -- fact_sales : one row per Silver order line
        INSERT INTO gold.fact_sales
            (order_id, date_key, customer_key, product_key, payment_key, device_key,
             unit_price, quantity, discount_pct, gross_amount, discount_amount, net_amount, customer_rating,
             order_status, discount_band, is_discounted, is_returned, load_datetime)
        SELECT s.order_id,
               CONVERT(INT, CONVERT(CHAR(8), s.order_date, 112)),
               c.customer_key, p.product_key, pm.payment_key, dv.device_key,
               s.unit_price, s.quantity, s.discount_pct, s.gross_amount, s.discount_amount, s.net_amount,
               s.customer_rating,
               s.order_status, s.discount_band, s.is_discounted, s.is_returned, s.load_datetime
        FROM silver.orders_clean        AS s
        JOIN gold.dim_customer          AS c  ON c.customer_id       = s.customer_id
        JOIN gold.dim_product           AS p  ON p.product_id        = s.product_id
        JOIN gold.dim_payment           AS pm ON pm.payment_method   = s.payment_method
        JOIN gold.dim_device            AS dv ON dv.device           = s.device
        ORDER BY s.order_date, s.order_id, s.product_id;

        SELECT @fact_rows = COUNT(*) FROM gold.fact_sales;
        IF @fact_rows <> @silver_rows
            THROW 50202, N'gold.fact_sales row count differs from silver.orders_clean. Transaction rolled back.', 1;

    COMMIT TRANSACTION;

    PRINT CONCAT(N'Gold load OK | silver rows = ', @silver_rows, N' | fact_sales rows = ', @fact_rows);

END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO


/* =============================================================================
   SECTION 3 - RECONCILIATION  (Silver vs Gold)   -> every status must be PASS
   Save this output (screenshot / export) - it is part of the M3 deliverable.
   ============================================================================= */

/* R1  Totals: Silver vs Gold (all lines, then Delivered / Returned / Cancelled) */
SELECT r.check_name,
       r.silver_value,
       r.gold_value,
       CASE WHEN r.silver_value = r.gold_value THEN N'PASS' ELSE N'FAIL' END AS status
FROM (SELECT COUNT(*)                                                                 AS rows_n,
             COUNT(DISTINCT order_id)                                                 AS orders_n,
             COUNT(DISTINCT customer_id)                                              AS customers_n,
             COUNT(DISTINCT product_id)                                               AS products_n,
             SUM(gross_amount)                                                        AS gross,
             SUM(discount_amount)                                                     AS disc,
             SUM(net_amount)                                                          AS net,
             SUM(CAST(quantity AS INT))                                               AS units,
             SUM(CASE WHEN order_status = N'Delivered' THEN gross_amount    ELSE 0 END) AS d_gross,
             SUM(CASE WHEN order_status = N'Delivered' THEN discount_amount ELSE 0 END) AS d_disc,
             SUM(CASE WHEN order_status = N'Delivered' THEN net_amount      ELSE 0 END) AS d_net,
             SUM(CASE WHEN order_status = N'Delivered' THEN CAST(quantity AS INT) ELSE 0 END) AS d_units,
             COUNT(DISTINCT CASE WHEN order_status = N'Delivered' THEN order_id END)  AS d_orders,
             SUM(CASE WHEN order_status = N'Returned'  THEN net_amount ELSE 0 END)    AS r_net,
             SUM(CASE WHEN order_status = N'Returned'  THEN 1 ELSE 0 END)            AS r_lines,
             SUM(CASE WHEN order_status = N'Cancelled' THEN 1 ELSE 0 END)             AS c_lines
      FROM silver.orders_clean) AS s
CROSS JOIN
     (SELECT COUNT(*)                                                                 AS rows_n,
             COUNT(DISTINCT f.order_id)                                               AS orders_n,
             COUNT(DISTINCT dc.customer_id)                                           AS customers_n,
             COUNT(DISTINCT f.product_key)                                            AS products_n,
             SUM(f.gross_amount)                                                      AS gross,
             SUM(f.discount_amount)                                                   AS disc,
             SUM(f.net_amount)                                                        AS net,
             SUM(CAST(f.quantity AS INT))                                             AS units,
             SUM(CASE WHEN f.order_status = N'Delivered' THEN f.gross_amount    ELSE 0 END) AS d_gross,
             SUM(CASE WHEN f.order_status = N'Delivered' THEN f.discount_amount ELSE 0 END) AS d_disc,
             SUM(CASE WHEN f.order_status = N'Delivered' THEN f.net_amount      ELSE 0 END) AS d_net,
             SUM(CASE WHEN f.order_status = N'Delivered' THEN CAST(f.quantity AS INT) ELSE 0 END) AS d_units,
             COUNT(DISTINCT CASE WHEN f.order_status = N'Delivered' THEN f.order_id END) AS d_orders,
             SUM(CASE WHEN f.order_status = N'Returned'  THEN f.net_amount ELSE 0 END)   AS r_net,
             SUM(CASE WHEN f.order_status = N'Returned'  THEN 1 ELSE 0 END)           AS r_lines,
             SUM(CASE WHEN f.order_status = N'Cancelled' THEN 1 ELSE 0 END)           AS c_lines
      FROM gold.fact_sales AS f
      JOIN gold.dim_customer AS dc ON dc.customer_key = f.customer_key
      ) AS g
CROSS APPLY (VALUES
    (N'Row count (order lines)',            CAST(s.rows_n      AS DECIMAL(18,2)), CAST(g.rows_n      AS DECIMAL(18,2))),
    (N'Distinct orders',                    CAST(s.orders_n    AS DECIMAL(18,2)), CAST(g.orders_n    AS DECIMAL(18,2))),
    (N'Distinct customers',                 CAST(s.customers_n AS DECIMAL(18,2)), CAST(g.customers_n AS DECIMAL(18,2))),
    (N'Distinct products',                  CAST(s.products_n  AS DECIMAL(18,2)), CAST(g.products_n  AS DECIMAL(18,2))),
    (N'SUM gross_amount (all)',             CAST(s.gross       AS DECIMAL(18,2)), CAST(g.gross       AS DECIMAL(18,2))),
    (N'SUM discount_amount (all)',          CAST(s.disc        AS DECIMAL(18,2)), CAST(g.disc        AS DECIMAL(18,2))),
    (N'SUM net_amount (all)',               CAST(s.net         AS DECIMAL(18,2)), CAST(g.net         AS DECIMAL(18,2))),
    (N'SUM quantity (all)',                 CAST(s.units       AS DECIMAL(18,2)), CAST(g.units       AS DECIMAL(18,2))),
    (N'Delivered - Gross Sales',            CAST(s.d_gross     AS DECIMAL(18,2)), CAST(g.d_gross     AS DECIMAL(18,2))),
    (N'Delivered - Discount Amount',        CAST(s.d_disc      AS DECIMAL(18,2)), CAST(g.d_disc      AS DECIMAL(18,2))),
    (N'Delivered - Net Revenue',            CAST(s.d_net       AS DECIMAL(18,2)), CAST(g.d_net       AS DECIMAL(18,2))),
    (N'Delivered - Units Sold',             CAST(s.d_units     AS DECIMAL(18,2)), CAST(g.d_units     AS DECIMAL(18,2))),
    (N'Delivered - Orders',                 CAST(s.d_orders    AS DECIMAL(18,2)), CAST(g.d_orders    AS DECIMAL(18,2))),
    (N'Returned - Value (net)',             CAST(s.r_net       AS DECIMAL(18,2)), CAST(g.r_net       AS DECIMAL(18,2))),
    (N'Returned - Lines',                   CAST(s.r_lines     AS DECIMAL(18,2)), CAST(g.r_lines     AS DECIMAL(18,2))),
    (N'Cancelled - Lines',                  CAST(s.c_lines     AS DECIMAL(18,2)), CAST(g.c_lines     AS DECIMAL(18,2)))
) AS r(check_name, silver_value, gold_value);

/* R2  Structure + integrity checks (expected value vs actual) */
WITH chk AS
(
    SELECT N'dim_date rows (2024-01-01..2025-12-31)' AS check_name, 731 AS expected_value,
           (SELECT COUNT(*) FROM gold.dim_date) AS actual_value
    UNION ALL SELECT N'dim_customer: distinct customer_id = Silver distinct customers',
           (SELECT COUNT(DISTINCT customer_id) FROM silver.orders_clean),
           (SELECT COUNT(DISTINCT customer_id) FROM gold.dim_customer)
    UNION ALL SELECT N'dim_customer rows = Silver distinct customer_id (one row per customer)',
           (SELECT COUNT(DISTINCT customer_id) FROM silver.orders_clean),
           (SELECT COUNT(*) FROM gold.dim_customer)
    UNION ALL SELECT N'dim_customer customer_age = MAX(Silver customer_age)',
           (SELECT COUNT(*) FROM
              (SELECT customer_id, MAX(customer_age) AS max_age
               FROM silver.orders_clean GROUP BY customer_id) AS expected
            JOIN gold.dim_customer AS actual ON actual.customer_id = expected.customer_id
            WHERE ISNULL(CAST(actual.customer_age AS INT), -1) <> ISNULL(CAST(expected.max_age AS INT), -1)),
           0
    UNION ALL SELECT N'dim_product rows = Silver distinct products',
           (SELECT COUNT(DISTINCT product_id) FROM silver.orders_clean),
           (SELECT COUNT(*) FROM gold.dim_product)
    UNION ALL SELECT N'Countries in dim_customer', 8,
           (SELECT COUNT(DISTINCT customer_country) FROM gold.dim_customer)
    UNION ALL SELECT N'Categories in dim_product', 6,
           (SELECT COUNT(DISTINCT category) FROM gold.dim_product)
    UNION ALL SELECT N'Sub-categories in dim_product', 18,
           (SELECT COUNT(DISTINCT sub_category) FROM gold.dim_product)
    UNION ALL SELECT N'dim_device rows', 3,
           (SELECT COUNT(*) FROM gold.dim_device)
    UNION ALL SELECT N'dim_payment rows (4 methods + Unknown)', 5,
           (SELECT COUNT(*) FROM gold.dim_payment)
    UNION ALL SELECT N'Fact rows with a NULL foreign key', 0,
           (SELECT COUNT(*) FROM gold.fact_sales
            WHERE date_key IS NULL OR customer_key IS NULL OR product_key IS NULL
               OR payment_key IS NULL OR device_key IS NULL)
    UNION ALL SELECT N'order_status (fact) or age_group (dim_customer) outside the official values', 0,
           (SELECT COUNT(*) FROM gold.fact_sales
            WHERE order_status NOT IN (N'Delivered', N'Returned', N'Cancelled'))
         + (SELECT COUNT(*) FROM gold.dim_customer
            WHERE age_group NOT IN (N'18-24', N'25-34', N'35-44', N'45+', N'Unknown'))
    UNION ALL SELECT N'Orphan foreign keys (fact row without a dimension row)', 0,
           (SELECT COUNT(*) FROM gold.fact_sales AS f
            WHERE NOT EXISTS (SELECT 1 FROM gold.dim_date           WHERE date_key           = f.date_key)
               OR NOT EXISTS (SELECT 1 FROM gold.dim_customer       WHERE customer_key       = f.customer_key)
               OR NOT EXISTS (SELECT 1 FROM gold.dim_product        WHERE product_key        = f.product_key)
               OR NOT EXISTS (SELECT 1 FROM gold.dim_payment        WHERE payment_key        = f.payment_key)
               OR NOT EXISTS (SELECT 1 FROM gold.dim_device         WHERE device_key         = f.device_key))
    UNION ALL SELECT N'Duplicate order lines in fact (order_id + product_key)', 0,
           (SELECT COUNT(*) - COUNT(DISTINCT CONCAT(order_id, N'|', product_key)) FROM gold.fact_sales)
    UNION ALL SELECT N'Fact lines whose order/product/payment/device/date attributes differ from Silver (via dimensions)', 0,
           (SELECT COUNT(*)
            FROM silver.orders_clean        AS s
            JOIN gold.dim_product           AS p  ON p.product_id = s.product_id
            JOIN gold.fact_sales            AS f  ON f.order_id = s.order_id AND f.product_key = p.product_key
            JOIN gold.dim_customer          AS c  ON c.customer_key        = f.customer_key
            JOIN gold.dim_payment           AS pm ON pm.payment_key        = f.payment_key
            JOIN gold.dim_device            AS dv ON dv.device_key         = f.device_key
            JOIN gold.dim_date              AS d  ON d.date_key            = f.date_key
            WHERE c.customer_id       <> s.customer_id
               OR c.customer_gender   <> s.customer_gender
               OR c.customer_country  <> s.customer_country
               OR p.product_name      <> s.product_name
               OR p.category          <> s.category
               OR p.sub_category      <> s.sub_category
               OR pm.payment_method   <> s.payment_method
               OR dv.device           <> s.device
               OR f.order_status      <> s.order_status
               OR d.full_date         <> s.order_date
               OR f.unit_price        <> s.unit_price
               OR f.discount_pct      <> s.discount_pct
               OR f.discount_band     <> s.discount_band
               OR f.is_returned       <> s.is_returned
               OR f.is_discounted     <> s.is_discounted
               OR ISNULL(CAST(f.customer_rating AS INT), -1) <> ISNULL(CAST(s.customer_rating AS INT), -1))
)
SELECT check_name, expected_value, actual_value,
       CASE WHEN expected_value = actual_value THEN N'PASS' ELSE N'FAIL' END AS status
FROM chk;
GO


/* =============================================================================
   SECTION 4 - KPI BASELINE FROM GOLD  (read-only, file 01 definitions)
   Hand this to M9-M12: Power BI and Streamlit totals must match these numbers.
   ============================================================================= */
SELECT
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.gross_amount    END)                                        AS gross_sales,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.discount_amount END)                                        AS discount_amount,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.net_amount      END)                                        AS net_revenue,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.discount_amount END) * 1.0
      / NULLIF(SUM(CASE WHEN f.order_status = N'Delivered' THEN f.gross_amount END), 0)                            AS discount_rate,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN CAST(f.quantity AS INT) END)                                  AS units_sold,
    COUNT(DISTINCT CASE WHEN f.order_status = N'Delivered' THEN f.order_id END)                                    AS orders,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.net_amount END) * 1.0
      / NULLIF(COUNT(DISTINCT CASE WHEN f.order_status = N'Delivered' THEN f.order_id END), 0)                     AS aov,
    SUM(CASE WHEN f.order_status = N'Returned' THEN 1 ELSE 0 END) * 1.0
      / NULLIF(SUM(CASE WHEN f.order_status IN (N'Delivered', N'Returned') THEN 1 ELSE 0 END), 0)                  AS return_rate,
    SUM(CASE WHEN f.order_status = N'Returned' THEN f.net_amount END)                                              AS returned_value,
    SUM(CASE WHEN f.order_status = N'Cancelled' THEN 1 ELSE 0 END) * 1.0 / COUNT(*)                                AS cancellation_rate,
    COUNT(DISTINCT CASE WHEN f.order_status = N'Delivered' THEN dc.customer_id END)                                AS active_customers,
    SUM(CASE WHEN f.order_status = N'Delivered' THEN f.net_amount END) * 1.0
      / NULLIF(COUNT(DISTINCT CASE WHEN f.order_status = N'Delivered' THEN dc.customer_id END), 0)                 AS revenue_per_customer,
    AVG(CAST(f.customer_rating AS DECIMAL(5,2)))                                                                   AS avg_rating,
    SUM(CASE WHEN f.discount_pct > 0 THEN 1 ELSE 0 END) * 1.0 / COUNT(*)                                           AS discounted_share,
    (SELECT COUNT(*) FROM (SELECT d2.customer_id
                           FROM gold.fact_sales AS f2
                           JOIN gold.dim_customer AS d2 ON d2.customer_key = f2.customer_key
                           GROUP BY d2.customer_id HAVING COUNT(DISTINCT f2.order_id) >= 2) AS rc) * 1.0
      / COUNT(DISTINCT dc.customer_id)                                                                             AS repeat_customer_rate
FROM gold.fact_sales AS f
JOIN gold.dim_customer AS dc ON dc.customer_key = f.customer_key;
GO
