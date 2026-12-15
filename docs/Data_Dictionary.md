# Data Dictionary: Raw Orders Dataset

| | |
|---|---|
| **Source file** | Data_Raw_ASOS_Style_Orders.csv |
| **Columns** | 17 |
| **Grain** | One order line (one product within one order) |
| **Encoding / Delimiter** | UTF-8, comma-separated |
| **Date format** | YYYY-MM-DD |

> **Layer note:** In the Bronze layer, all columns are stored as text (NVARCHAR), exactly as received. The SQL types below are the target types for the Silver and Gold layers, where type casting, deduplication and standardization are applied.

## 1. Raw Columns

| # | Column | Raw Type | Silver SQL Type | Description | Example | Allowed Values / Format | Known Raw Issues |
|---|---|---|---|---|---|---|---|
| 1 | order_id | Text | VARCHAR(12) | Unique order identifier. Appears on multiple rows when an order contains more than one product. | ORD-100001 | `ORD-` followed by 6 digits | May repeat because of duplicate rows. |
| 2 | order_date | Text (date) | DATE | Date the order was placed. | 2024-01-01 | 2024-01-01 to 2025-12-31 | None |
| 3 | customer_id | Text | VARCHAR(10) | Unique, persistent customer code. | C00067 | `C` followed by 5 digits | None |
| 4 | customer_age | Integer | TINYINT NULL | Customer age in years. Constant per customer. | 29 | 18 to 65 | Missing values (NULL). |
| 5 | customer_gender | Text | VARCHAR(10) | Customer gender. | Female | Female, Male | None |
| 6 | customer_country | Text | VARCHAR(30) | Customer country (billing and delivery). | United Kingdom | 8 countries (see 3.1) | Inconsistent spelling of the same country (abbreviations, casing, extra spaces). |
| 7 | product_id | Text | VARCHAR(10) | Unique product code (SKU). | P0023 | `P` followed by 4 digits | None |
| 8 | product_name | Text | NVARCHAR(60) | Product display name. | Cargo Jeans | n/a | None |
| 9 | category | Text | VARCHAR(30) | Top-level product category. | Womenswear | 6 categories (see 3.2) | Inconsistent casing and extra spaces. |
| 10 | sub_category | Text | VARCHAR(30) | Second-level product category. | Jeans | 18 sub-categories (see 3.2) | Extra spaces. |
| 11 | unit_price | Decimal | DECIMAL(10,2) | Price of one unit in GBP before discount. | 46.99 | > 0 | None |
| 12 | quantity | Integer | TINYINT | Number of units in the order line. | 1 | 1 to 3 | None |
| 13 | discount_pct | Integer | TINYINT | Discount percentage applied to the line (0 = no discount). | 20 | 0, 10, 15, 20, 25, 30, 40, 50 | None |
| 14 | payment_method | Text | VARCHAR(30) | Payment method used for the order. | PayPal | Credit/Debit Card, PayPal, Klarna, Apple Pay | Missing values (NULL). |
| 15 | device | Text | VARCHAR(20) | Device or channel used to place the order. | Mobile App | Mobile App, Mobile Web, Desktop | None |
| 16 | order_status | Text | VARCHAR(15) | Final status of the line. | Delivered | Delivered, Returned, Cancelled | None |
| 17 | customer_rating | Integer | TINYINT NULL | Customer review score for the line, from 1 to 5. | 4 | 1 to 5, or NULL | NULL is expected (no review) and is not a quality issue. Do not impute. |

## 2. Calculated Columns

These columns are not in the raw file. They are created in the Silver or Gold layer, or as measures in Power BI.

| Column / Measure | Formula | Type | Layer | Purpose |
|---|---|---|---|---|
| gross_amount | unit_price × quantity | DECIMAL(12,2) | Silver | Line revenue before discount. |
| discount_amount | gross_amount × discount_pct / 100 | DECIMAL(12,2) | Silver | Discount value. |
| net_amount | gross_amount − discount_amount | DECIMAL(12,2) | Silver | Line revenue after discount. Filter on Delivered to compute Net Revenue. |
| order_year / order_quarter / order_month | Derived from order_date | INT | Silver / dim_date | Time-based analysis. |
| age_group | 18-24, 25-34, 35-44, 45+, Unknown | VARCHAR(10) | Silver / dim_customer | Analysis by age group. |
| discount_band | No Discount (0), Low (10-20), Medium (25-30), High (40-50) | VARCHAR(20) | Silver / Gold | Analysis of discount impact. |
| is_returned | 1 if order_status = 'Returned', otherwise 0 | BIT | Silver | Target variable for the classification model. |
| is_discounted | 1 if discount_pct > 0, otherwise 0 | BIT | Silver | Discount analysis. |
| Net Revenue, AOV, Return Rate, etc. | See `01_Business_Context_and_KPIs.md` | Measure | Power BI (DAX) / Python | KPIs. |

## 3. Reference Lists

### 3.1 Countries (8)

United Kingdom, United States, Germany, France, Australia, Italy, Spain, Netherlands

### 3.2 Product Hierarchy (6 categories, 18 sub-categories)

| Category | Sub-Categories |
|---|---|
| Womenswear | Dresses, Tops, Jeans |
| Menswear | T-Shirts, Hoodies, Jackets |
| Footwear | Trainers, Boots, Sandals |
| Accessories | Bags, Jewellery, Sunglasses |
| Beauty | Skincare, Makeup, Hair Care |
| Activewear | Leggings, Sports Tops, Training Shorts |

### 3.3 Allowed Values After Cleaning

| Column | Allowed Values |
|---|---|
| payment_method | Credit/Debit Card, PayPal, Klarna, Apple Pay, Unknown (for missing values) |
| device | Mobile App, Mobile Web, Desktop |
| order_status | Delivered, Returned, Cancelled |
| customer_gender | Female, Male |

## 4. Data Notes

- **Grain and key:** One row is one product within one order. An order has 1 to 4 rows. The logical key of a row is `order_id` + `product_id`.
- **Customer attributes:** Age, gender and country are constant per `customer_id`. Device and payment method can change from one order to the next.
- **Currency:** All `unit_price` values are in GBP (£), regardless of the customer's country.
- **Discount:** `discount_pct` is stored at line level. There is no post-discount price column, so it must be calculated (see Section 2).
- **Ratings:** `customer_rating` is empty for most rows, which is expected. Do not delete rows because of it.
- **Missing age handling:**
  - Missing `customer_age` values remain NULL. No numeric imputation is applied.
  - For grouping, missing ages are assigned to an additional `age_group` category named "Unknown".
  - Original `customer_age` values are never modified.
- **Data quality management:** The raw file contains known quality issues: duplicate rows, inconsistent spelling of countries and categories, and missing values. They are profiled in the Bronze layer, resolved in the Silver layer, and each issue is recorded in a Data Quality Log with its row count and the treatment applied.
