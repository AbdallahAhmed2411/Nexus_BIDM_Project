-- ============================================================================
-- BIDM - ASOS Online Retail Analytics
-- File     : 05_dashboard_views.sql
-- Content  : A) OLAP operations 1-5 (Slice, Dice, Roll-Up, Drill-Down, Pivot)
--              B) Dashboard 1 views (3)      C) Dashboard 2 views (3)
-- Database : ASOS_DWH (Gold Star Schema)
-- ============================================================================

USE ASOS_DWH;
GO

-- ============================================================================
-- OLAP Operation 1: SLICE
-- Description :- Fixes the time dimension to a single year (2025) to analyze
--               sales performance and return rates across product categories.
-- Business Qs :- Answers Q2 (top-performing categories) & Q3 (return losses).
-- ============================================================================

SELECT 
    p.category,
    COUNT(DISTINCT CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.order_id END) AS delivered_orders,
    SUM(CASE 
        WHEN f.order_status = 'Delivered' 
        THEN f.quantity ELSE 0 END) AS units_sold,
    SUM(CASE 
        WHEN f.order_status = 'Delivered' 
        THEN f.net_amount ELSE 0 END) AS net_revenue,
    SUM(CASE 
        WHEN f.order_status = 'Returned' 
        THEN f.net_amount ELSE 0 END) AS returned_value,
    CAST(
        SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN 1.0
            ELSE 0 
            END) * 100.0 / NULLIF(SUM(CASE 
                                     WHEN f.order_status IN ('Delivered', 'Returned') 
                                     THEN 1 
                                     ELSE 0 
                                     END), 0) AS DECIMAL(5,2)) AS return_rate_pct
FROM gold.fact_sales f
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_product p 
ON f.product_key = p.product_key
WHERE d.order_year = 2025
GROUP BY p.category
ORDER BY net_revenue DESC;



-- ============================================================================
-- OLAP Operation 2: DICE
-- Description : Filters across multiple dimensions simultaneously (Year = 2025,
--               selected countries, and top product categories) to compare
--               net revenue, order volume, and AOV across key markets.
-- Business Qs : Answers Q2 (category performance) & Q6 (country AOV & revenue).
-- ============================================================================


SELECT 
    c.customer_country,
    p.category,
    COUNT(DISTINCT CASE 
                WHEN f.order_status = 'Delivered' 
                THEN f.order_id END) AS delivered_orders,
    SUM(CASE 
           WHEN f.order_status = 'Delivered' 
           THEN f.net_amount ELSE 0 END) AS net_revenue,
    CAST(
        SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.net_amount 
            ELSE 0 
            END) / NULLIF(COUNT(DISTINCT CASE 
                                            WHEN f.order_status = 'Delivered' 
                                            THEN f.order_id 
                                            END), 0) AS DECIMAL(10,2)) AS avg_value_per_order_in_category
FROM gold.fact_sales f
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_product p 
ON f.product_key = p.product_key
JOIN gold.dim_customer c 
ON f.customer_key = c.customer_key
WHERE d.order_year = 2025
  AND c.customer_country IN ('United Kingdom', 'Germany', 'United States')
  AND p.category IN ('Footwear', 'Menswear', 'Womenswear')
GROUP BY c.customer_country, p.category
ORDER BY c.customer_country, net_revenue DESC;



-- ============================================================================
-- Supplementary Query for Q6: True Country-Level AOV (All Countries, 2025)
-- Description : Calculates true Average Order Value (AOV) per country without
--               splitting orders by product category.
-- ============================================================================


SELECT 
    c.customer_country,
    COUNT(DISTINCT CASE 
                WHEN f.order_status = 'Delivered' 
                THEN f.order_id END) AS delivered_orders,
    SUM(CASE 
           WHEN f.order_status = 'Delivered' 
           THEN f.net_amount ELSE 0 END) AS net_revenue,
    CAST(
        SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.net_amount 
            ELSE 0 
            END) / NULLIF(COUNT(DISTINCT CASE 
                                            WHEN f.order_status = 'Delivered' 
                                            THEN f.order_id 
                                            END), 0) AS DECIMAL(10,2)) AS true_country_aov
FROM gold.fact_sales f
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_customer c 
ON f.customer_key = c.customer_key
WHERE d.order_year = 2025
GROUP BY c.customer_country
ORDER BY net_revenue DESC;


-- ============================================================================
-- OLAP Operation 3: ROLL-UP
-- Description : Aggregates sales and return metrics upward along the product
--               hierarchy from Sub-Category -> Category -> Grand Total.
-- Business Qs : Answers Q2 (category & sub-category revenue) & Q3 (returns).
-- ============================================================================


SELECT 
    CASE 
        WHEN GROUPING(p.category) = 1 
        THEN 'ALL CATEGORIES (Grand Total)'
        ELSE p.category 
    END AS category,
    CASE 
        WHEN GROUPING(p.category) = 1 
        THEN '---'
        WHEN GROUPING(p.sub_category) = 1 
        THEN 'Category Subtotal'
        ELSE p.sub_category 
    END AS sub_category,
    SUM(CASE 
        WHEN f.order_status = 'Delivered' 
        THEN f.quantity 
        ELSE 0 
    END) AS units_sold,
    SUM(CASE 
        WHEN f.order_status = 'Delivered' 
        THEN f.net_amount 
        ELSE 0 
    END) AS net_revenue,
    SUM(CASE 
        WHEN f.order_status = 'Returned' 
        THEN f.net_amount 
        ELSE 0 
    END) AS returned_value,
    CAST(
        SUM(CASE 
                WHEN f.order_status = 'Returned' 
                THEN 1.0 
                ELSE 0 
            END) * 100.0 / NULLIF(SUM(CASE 
                                        WHEN f.order_status IN ('Delivered', 'Returned') 
                                        THEN 1 
                                        ELSE 0 
                                      END), 0) AS DECIMAL(5,2)) AS return_rate_pct
FROM gold.fact_sales f
JOIN gold.dim_product p 
ON f.product_key = p.product_key
GROUP BY ROLLUP(p.category, p.sub_category)
ORDER BY 
    GROUPING(p.category),
    p.category,
    GROUPING(p.sub_category),
    net_revenue DESC;


-- ============================================================================
-- OLAP Operation 4: DRILL-DOWN (3 Levels)
-- Description :- Breaks down sales and customer metrics from Category ->
--               Sub-Category -> Product Name to inspect revenue, active
--               customers, and return rates at a granular level.
-- Business Qs :- Answers granular product & market performance and return
--               behavior (excluding 'Cancelled' from return rate denominator).
-- ============================================================================

SELECT
    dp.category,
    dp.sub_category,
    dp.product_name,
    COUNT(DISTINCT fs.order_id) AS total_orders,
    COUNT(DISTINCT dc.customer_id) AS customers_any_status,   -- RENAMED (was active_customers): any order status
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END) AS net_revenue_delivered,
    CAST(
        1.0 * SUM(CASE WHEN fs.order_status = 'Returned' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN fs.order_status <> 'Cancelled' THEN 1 ELSE 0 END), 0)
        AS DECIMAL(10, 4)
    ) AS return_rate
FROM gold.fact_sales AS fs
INNER JOIN gold.dim_product AS dp
    ON fs.product_key = dp.product_key
INNER JOIN gold.dim_customer AS dc
    ON fs.customer_key = dc.customer_key
GROUP BY
    dp.category,
    dp.sub_category,
    dp.product_name
ORDER BY
    net_revenue_delivered DESC,
    dp.category,
    dp.sub_category;
GO

-- ============================================================================
-- OLAP Operation 5: PIVOT / STATUS BREAKDOWN BY CATEGORY
-- Description :- Pivots order status metrics (Delivered net revenue, Returned
--               amount, Cancelled amount) alongside non-cancelled orders and
--               active customers across product categories.
-- Business Qs :- Answers category-level revenue vs. returns/cancellations and
--               customer engagement for Marcus's analytical scope.
-- ============================================================================

SELECT
    dp.category,
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END) AS delivered_net_revenue,
    SUM(CASE WHEN fs.order_status = 'Returned' THEN fs.net_amount ELSE 0 END) AS returned_amount,
    SUM(CASE WHEN fs.order_status = 'Cancelled' THEN fs.net_amount ELSE 0 END) AS cancelled_amount,
    COUNT(DISTINCT CASE WHEN fs.order_status <> 'Cancelled' THEN fs.order_id END) AS non_cancelled_orders,
    COUNT(DISTINCT dc.customer_id) AS customers_any_status   -- RENAMED (was active_customers): any order status
FROM gold.fact_sales AS fs
INNER JOIN gold.dim_product AS dp
    ON fs.product_key = dp.product_key
INNER JOIN gold.dim_customer AS dc
    ON fs.customer_key = dc.customer_key
GROUP BY
    dp.category
ORDER BY
    delivered_net_revenue DESC;
GO


-- ============================================================================
-- VIEWS for Dashboard 1 (Merchandising & Returns)
-- Design: every measure is ADDITIVE (sums / line counts only) so Power BI and
-- Streamlit can re-aggregate after applying Year / Quarter / Category /
-- Country / Device filters. Rates are computed in the dashboard from
-- returned_lines / shipped_lines and discount_amount / gross_sales.
-- ============================================================================

-- ============================================================================
-- View 1: Monthly Sales & Returns Trend (2024 vs 2025)
-- Powers Dashboard 1: Monthly Net Revenue Trend & Seasonality (Q1)
-- ============================================================================

GO

CREATE OR ALTER VIEW gold.vw_d1_monthly_sales_trend 
AS
SELECT 
    d.order_year,
    d.order_quarter,
    d.quarter_name,
    d.order_month,
    d.month_name,
    d.year_month,
    p.category,
    c.customer_country,
    dv.device,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.gross_amount 
            ELSE 0 
        END) AS gross_sales,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.discount_amount 
            ELSE 0 
        END) AS discount_amount,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.net_amount 
            ELSE 0 
        END) AS net_revenue,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.quantity 
            ELSE 0 
        END) AS units_sold,
    SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN f.net_amount 
            ELSE 0 
        END) AS returned_value,
    SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN 1 
            ELSE 0 
        END) AS returned_lines,
    SUM(CASE 
            WHEN f.order_status IN ('Delivered', 'Returned') 
            THEN 1 
            ELSE 0 
        END) AS shipped_lines
FROM gold.fact_sales f
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_product p 
ON f.product_key = p.product_key
JOIN gold.dim_customer c 
ON f.customer_key = c.customer_key
JOIN gold.dim_device dv 
ON f.device_key = dv.device_key
GROUP BY d.order_year, d.order_quarter, d.quarter_name,
         d.order_month, d.month_name, d.year_month,
         p.category, c.customer_country, dv.device;

GO


-- ============================================================================
-- View 2: Category, Sub-Category & Top Products Performance
-- Powers Dashboard 1: Category Matrix, Top 10 Products & Return Rate (Q2, Q3)
-- ============================================================================

GO

CREATE OR ALTER VIEW gold.vw_d1_product_performance 
AS
SELECT 
    d.order_year,
    d.order_quarter,
    c.customer_country,
    dv.device,
    p.category,
    p.sub_category,
    p.product_id,
    p.product_name,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.gross_amount 
            ELSE 0 
        END) AS gross_sales,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.discount_amount 
            ELSE 0 
        END) AS discount_amount,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.net_amount 
            ELSE 0 
        END) AS net_revenue,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.quantity 
            ELSE 0 
        END) AS units_sold,
    SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN f.net_amount 
            ELSE 0 
        END) AS returned_value,
    SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN 1 
            ELSE 0 
        END) AS returned_lines,
    SUM(CASE 
            WHEN f.order_status IN ('Delivered', 'Returned') 
            THEN 1 
            ELSE 0 
        END) AS shipped_lines
FROM gold.fact_sales f
JOIN gold.dim_product p 
ON f.product_key = p.product_key
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_customer c 
ON f.customer_key = c.customer_key
JOIN gold.dim_device dv 
ON f.device_key = dv.device_key
GROUP BY d.order_year, d.order_quarter, c.customer_country, dv.device,
         p.category, p.sub_category, p.product_id, p.product_name;

GO


-- ============================================================================
-- View 3: Discount Band Impact on Revenue & Returns
-- Powers Dashboard 1: Return Rate by Discount Band & Discount Rate KPI (Q4, Q3)
-- ============================================================================


GO

CREATE OR ALTER VIEW gold.vw_d1_discount_impact 
AS
SELECT 
    d.order_year,
    d.order_quarter,
    c.customer_country,
    dv.device,
    p.category,
    f.discount_band,
    COUNT(*) AS total_lines,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.gross_amount 
            ELSE 0 
        END) AS gross_sales,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.discount_amount 
            ELSE 0 
        END) AS discount_amount,
    SUM(CASE 
            WHEN f.order_status = 'Delivered' 
            THEN f.net_amount 
            ELSE 0 
        END) AS net_revenue,
    SUM(CASE 
            WHEN f.order_status = 'Returned' 
            THEN 1 
            ELSE 0 
        END) AS returned_lines,
    SUM(CASE 
            WHEN f.order_status IN ('Delivered', 'Returned') 
            THEN 1 
            ELSE 0 
        END) AS shipped_lines
FROM gold.fact_sales f
JOIN gold.dim_product p 
ON f.product_key = p.product_key
JOIN gold.dim_date d 
ON f.date_key = d.date_key
JOIN gold.dim_customer c 
ON f.customer_key = c.customer_key
JOIN gold.dim_device dv 
ON f.device_key = dv.device_key
GROUP BY d.order_year, d.order_quarter, c.customer_country, dv.device,
         p.category, f.discount_band;

GO

-- ============================================================================
-- Dashboard 2 Saved Queries (Views) - Customer & Market (Marcus)
-- ============================================================================

-- 1) Customer analysis by country, age group, and gender
CREATE OR ALTER VIEW gold.vw_dash2_customer_market
AS
SELECT
    dc.customer_country,
    dc.age_group,
    dc.customer_gender,
    COUNT(DISTINCT CASE WHEN fs.order_status = 'Delivered' THEN dc.customer_id END) AS active_customers,   -- FIXED: Delivered customers only (KPI definition)
    COUNT(DISTINCT dc.customer_id) AS customers_any_status,
    COUNT(DISTINCT fs.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN fs.order_status <> 'Cancelled' THEN fs.order_id END) AS non_cancelled_orders,
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END) AS net_revenue_delivered,
    SUM(CASE WHEN fs.order_status = 'Returned' THEN fs.net_amount ELSE 0 END) AS returned_amount,
    CAST(
        1.0 * SUM(CASE WHEN fs.order_status = 'Returned' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN fs.order_status <> 'Cancelled' THEN 1 ELSE 0 END), 0)
        AS DECIMAL(10, 4)
    ) AS return_rate
FROM gold.fact_sales AS fs
INNER JOIN gold.dim_customer AS dc
    ON fs.customer_key = dc.customer_key
GROUP BY
    dc.customer_country,
    dc.age_group,
    dc.customer_gender;
GO

-- 2) Category and sub-category analysis across markets
CREATE OR ALTER VIEW gold.vw_dash2_category_country
AS
SELECT
    dc.customer_country,
    dp.category,
    dp.sub_category,
    COUNT(DISTINCT CASE WHEN fs.order_status = 'Delivered' THEN dc.customer_id END) AS active_customers,   -- FIXED: Delivered customers only (KPI definition)
    COUNT(DISTINCT dc.customer_id) AS customers_any_status,
    COUNT(DISTINCT CASE WHEN fs.order_status <> 'Cancelled' THEN fs.order_id END) AS non_cancelled_orders,
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.quantity ELSE 0 END) AS delivered_units,
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END) AS net_revenue_delivered,
    CAST(
        1.0 * SUM(CASE WHEN fs.order_status = 'Returned' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN fs.order_status <> 'Cancelled' THEN 1 ELSE 0 END), 0)
        AS DECIMAL(10, 4)
    ) AS return_rate
FROM gold.fact_sales AS fs
INNER JOIN gold.dim_customer AS dc
    ON fs.customer_key = dc.customer_key
INNER JOIN gold.dim_product AS dp
    ON fs.product_key = dp.product_key
GROUP BY
    dc.customer_country,
    dp.category,
    dp.sub_category;
GO

-- 3) Market summary for active customers, orders, and net revenue
CREATE OR ALTER VIEW gold.vw_dash2_market_summary
AS
SELECT
    dc.customer_country,
    COUNT(DISTINCT CASE WHEN fs.order_status = 'Delivered' THEN dc.customer_id END) AS active_customers,   -- FIXED: Delivered customers only (KPI definition)
    COUNT(DISTINCT dc.customer_id) AS customers_any_status,
    COUNT(DISTINCT CASE WHEN fs.order_status <> 'Cancelled' THEN fs.order_id END) AS non_cancelled_orders,
    SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END) AS net_revenue_delivered,
    CAST(
        1.0 * SUM(CASE WHEN fs.order_status = 'Delivered' THEN fs.net_amount ELSE 0 END)
        / NULLIF(COUNT(DISTINCT CASE WHEN fs.order_status = 'Delivered' THEN dc.customer_id END), 0)   -- FIXED: divide by Delivered customers
        AS DECIMAL(12, 2)
    ) AS revenue_per_active_customer,
    CAST(
        1.0 * SUM(CASE WHEN fs.order_status = 'Returned' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN fs.order_status <> 'Cancelled' THEN 1 ELSE 0 END), 0)
        AS DECIMAL(10, 4)
    ) AS return_rate
FROM gold.fact_sales AS fs
INNER JOIN gold.dim_customer AS dc
    ON fs.customer_key = dc.customer_key
GROUP BY
    dc.customer_country;
GO

-- Sample check for Dashboard 2 views
-- View 1
SELECT TOP 10 * FROM gold.vw_dash2_customer_market
ORDER BY net_revenue_delivered DESC;
GO

-- View 2 
SELECT TOP 10 * FROM gold.vw_dash2_category_country
WHERE customer_country = 'Australia'
ORDER BY net_revenue_delivered DESC;
GO

-- View 3
SELECT * FROM gold.vw_dash2_market_summary
ORDER BY net_revenue_delivered DESC;
GO