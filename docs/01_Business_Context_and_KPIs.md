# Business Context, Stakeholders & KPIs

| | |
|---|---|
| **Company** | ASOS (UK online fashion, accessories and beauty retailer) |
| **Dataset** | Synthetic data modeled on the operational schema of ASOS order data |
| **Analysis Period** | 2024-01-01 to 2025-12-31 |
| **Reporting Currency** | GBP (£) |

> **Data Disclaimer:** The dataset is synthetically generated to replicate the structure and behavioral patterns of ASOS online retail data. It is not ASOS's actual data. All names, entities, transactions and figures are simulated and used for analytical and academic purposes only.

This is the reference document for the project. Every technical deliverable (SQL, EDA, machine learning, dashboards) must trace back to one of the business questions defined in Section 4.

## 1. Company & Operational Overview

ASOS is a UK-based online retailer of fashion, accessories and beauty products, serving customers in multiple countries. It operates a direct-to-consumer (B2C) retail model. All sales are made through its website or mobile app, with no physical stores, so strategic and operational decisions depend on transactional data.

Four characteristics of the business shape the analysis:

- **High return dynamics:** Customers buy apparel without trying it on, so return rates are high and are the company's main operational challenge and a key driver of margin.
- **Promotional seasonality:** Sales volume and discount usage change markedly around major sale events: Black Friday, the January sale and the July sale.
- **Payment behavior:** Deferred-payment methods such as Klarna (Buy Now, Pay Later) show different order-value and return patterns from card and digital-wallet payments.
- **Multi-channel purchasing:** Customers order through the Mobile App, Mobile Web or Desktop, and purchasing and return behavior differs by channel.

## 2. Business Problem & Project Objective

Management sees the company growing, but there is no single, unified view that answers the questions below. As a result, key merchandising and marketing decisions are made on intuition rather than evidence.

| Focus Area | Business Problem | Business Impact |
|---|---|---|
| **Products & Categories** | It is not known which categories and products generate the highest true revenue, after cancellations and returns. | Budget and inventory cannot be directed to the right categories. |
| **Returns & Discounts** | Returns erode a large share of sales, and discounts are distributed without measuring their effect. | Every return means lost revenue plus shipping and processing costs. |
| **Customers & Markets** | There is no clear segmentation of customers by value, and no standard comparison across countries, devices and payment methods. | Marketing relies on broad campaigns instead of targeted ones. |

> **Project Objective:** Build a Business Intelligence and Data Mining solution that gives management a clear, trusted view of sales, returns and customers, and produces data-driven strategic recommendations to increase **Net Revenue** and reduce **return-related losses**.

## 3. Key Stakeholders

The solution serves two stakeholders. Each has a dedicated dashboard, built in both Power BI and Python (Streamlit).

| Stakeholder | Role | Primary Focus Areas | Dashboard |
|---|---|---|---|
| **Sophie Bennett** (fictional persona) | Head of Merchandising & Trading | Category and product performance, returns, discounts, products purchased together | Dashboard 1: Merchandising & Returns |
| **Marcus Hale** (fictional persona) | Head of Customer & Marketing | Customers, countries, devices, payment methods, customer segments (RFM), repeat purchase | Dashboard 2: Customer & Market |

## 4. Business Questions

Every insight produced by the project answers one or more of the questions below. BQ1–BQ5 serve Sophie Bennett, BQ6–BQ9 serve Marcus Hale, and BQ10 serves both.

| ID | Business Question | Stakeholder | Analytical Approach |
|---|---|---|---|
| **BQ1** | How do revenue and units sold trend by month, quarter and year, and is there seasonality? | Sophie Bennett | OLAP + Dashboard |
| **BQ2** | Which categories, sub-categories and products generate the highest Net Revenue? | Sophie Bennett | OLAP + EDA + Dashboard |
| **BQ3** | Which categories and products have the highest return rates, and how much revenue is lost to returns? | Sophie Bennett | OLAP + EDA + Dashboard |
| **BQ4** | How much do discounts contribute to revenue, do higher discounts lead to higher returns, and what is the impact of Black Friday? | Sophie Bennett | EDA + Dashboard |
| **BQ5** | Which products are frequently purchased together (for bundles and offers)? | Sophie Bennett | Association Rules |
| **BQ6** | Which countries generate the highest revenue, and does average order value differ between countries? | Marcus Hale | OLAP + Dashboard |
| **BQ7** | Which devices and payment methods perform best, and do Klarna or the device used affect return rates? | Marcus Hale | EDA + Dashboard |
| **BQ8** | What customer segments exist, and how much revenue does each contribute? | Marcus Hale | Clustering (RFM) |
| **BQ9** | What is the repeat-purchase rate, and how can the strongest customers be retained? | Marcus Hale | OLAP + Clustering |
| **BQ10** | Can we predict which order lines will be returned (return risk), and what are the key drivers? | Both | Classification |

## 5. Analytical Framework

| Level | Objective | Project Stage |
|---|---|---|
| **Descriptive** (what happened?) | Measure revenue, orders, returns and discounts by time, category, country and device. | Stages 2, 3, 4, 6 |
| **Diagnostic** (why did it happen?) | Identify the drivers of high return rates: category, discount, payment method, device, age. | Stages 4, 5 |
| **Predictive** (what will happen?) | Predict the probability that an order line is returned. | Stage 5 |
| **Segmentation** (who are our customers?) | Group customers by Recency, Frequency and Monetary value (RFM). | Stage 5 |
| **Prescriptive** (what should we do?) | Provide strategic recommendations based on all of the above. | Stage 7 |

## 6. Core Key Performance Indicators

> **Revenue rule:** All revenue KPIs are calculated on order lines with status **Delivered** only. **Returned** and **Cancelled** lines are not realized revenue.

| KPI | Formula | Primary Stakeholder |
|---|---|---|
| **Gross Sales** | SUM(unit_price × quantity) WHERE order_status = 'Delivered' | Both |
| **Discount Amount** | SUM(gross_amount × discount_pct / 100) WHERE order_status = 'Delivered' | Sophie Bennett |
| **Net Revenue** | Gross Sales − Discount Amount (Delivered only) | Both |
| **Discount Rate** | Discount Amount / Gross Sales | Sophie Bennett |
| **Units Sold** | SUM(quantity) WHERE order_status = 'Delivered' | Sophie Bennett |
| **Orders** | DISTINCTCOUNT(order_id) WHERE order_status = 'Delivered' | Both |
| **AOV** (Average Order Value) | Net Revenue / Orders | Marcus Hale |
| **Return Rate** | Returned lines / (Delivered lines + Returned lines); Cancelled lines excluded | Both |
| **Returned Value** | SUM(net_amount) WHERE order_status = 'Returned' | Sophie Bennett |
| **Cancellation Rate** | Cancelled lines / All lines | Marcus Hale |
| **Active Customers** | DISTINCTCOUNT(customer_id) WHERE order_status = 'Delivered' | Marcus Hale |
| **Repeat Customer Rate** | Customers with ≥ 2 distinct orders / All customers (all statuses) | Marcus Hale |
| **Revenue per Customer** | Net Revenue / Active Customers | Marcus Hale |
| **Avg Rating** | AVERAGE(customer_rating), non-null values only | Sophie Bennett |
| **Discounted Share** | Lines with discount_pct > 0 / All lines | Sophie Bennett |

## 7. Business Rules

These rules are agreed so that results are consistent across all deliverables.

| Rule | Definition |
|---|---|
| **Dataset grain** | One row is one product within one order (an order line). An order can contain one or more lines (1 to 4). |
| **Line statuses** | **Delivered:** shipped and retained by the customer. **Returned:** shipped and returned by the customer. **Cancelled:** cancelled before shipment. |
| **Analysis period** | 2024-01-01 to 2025-12-31. |
| **Currency** | All prices are in British pounds (£), regardless of the customer's country. |
| **Age groups** | 18-24, 25-34, 35-44, 45+, and Unknown (for missing ages). |
| **Discount bands** | No Discount (0), Low (10-20), Medium (25-30), High (40-50). |
| **RFM snapshot date** | 2026-01-01, used as the reference date to calculate Recency. |
| **Distinct counts** | Orders and customers are counted as distinct values. Counts at different category levels do not necessarily sum to the overall total, because one order can contain products from several categories. |
| **Data quality** | The raw file contains known quality issues (duplicate rows, inconsistent spelling of countries and categories, missing values). These are resolved in the Silver layer; the Bronze layer keeps the data as received. |

## 8. Business Glossary

### 8.1 Sales and Orders

| Term | Definition |
|---|---|
| **Order** | A single purchase by one customer on a given date, identified by an order ID. |
| **Order Line** | One product within an order. This is the grain of the dataset. |
| **Customer** | The purchasing individual, identified by a persistent customer ID. |
| **SKU / Product** | A specific product with a unique product code. |
| **Category / Sub-Category** | Two-level product classification: a top-level category with sub-categories beneath it. |
| **Unit Price** | Price of one unit before discount. |
| **Quantity** | Number of units in an order line. |
| **Discount %** | Percentage reduction applied to an order line. |
| **Gross Sales** | Sales before discount: unit price × quantity. |
| **Net Revenue** | Revenue after discount, excluding Returned and Cancelled lines. |
| **Units Sold** | Total quantity of units sold. |
| **AOV** (Average Order Value) | Net Revenue divided by the number of orders. |
| **Basket** | The full contents of an order (all products purchased together). |
| **Units per Order** | Average number of units per order: Units Sold / Orders. |

### 8.2 Returns, Cancellations and Payments

| Term | Definition |
|---|---|
| **Delivered** | The line was delivered and retained by the customer. Only these lines count as revenue. |
| **Returned** | The customer returned the product and was refunded. Lost revenue, but analytically important. |
| **Cancelled** | The order was cancelled before shipment. Neither revenue nor a return. |
| **Return Rate** | Share of shipped lines that were returned: Returned / (Delivered + Returned). |
| **Refund** | Money returned to the customer; equal to the value of the returned line. |
| **BNPL** (Buy Now, Pay Later) | A payment model that defers payment (for example, Klarna). It is associated with higher order volumes and, typically, higher returns. |
| **Payment Method** | How the customer pays: Credit/Debit Card, PayPal, Klarna or Apple Pay. |
| **Bracketing** | Buying several sizes or colors of an item with the intention of returning those that do not fit. A common driver of fashion returns. |

### 8.3 Customer and Marketing

| Term | Definition |
|---|---|
| **Channel / Device** | The channel used to order: Mobile App, Mobile Web or Desktop. |
| **Promotion / Sale** | A period of reduced prices, such as Black Friday, the January sale or the July sale. |
| **Seasonality** | A pattern that repeats every year, for example higher jacket sales in winter and dress sales in summer. |
| **Repeat Customer** | A customer with two or more distinct orders. |
| **Retention** | The company's ability to keep customers and get them to purchase again. |
| **Churn** | Customers who stop purchasing and do not return. |
| **CLV / LTV** (Customer Lifetime Value) | The total value a customer generates for the company over the entire relationship. |
| **Customer Segmentation** | Grouping customers into similar groups so that each can be targeted with a suitable campaign. |
| **RFM** | A segmentation method based on **R**ecency (time since last purchase), **F**requency (number of purchases) and **M**onetary value (total spend). |
| **Cross-sell / Bundle** | Selling a complementary product together with another, often as a combined offer. |
| **Market Basket Analysis** | Analysis of products purchased together in the same order. |

## 9. Stage-to-Question Traceability

| Stage | Key Deliverable | Business Questions Addressed |
|---|---|---|
| **2. Data Warehouse & ETL** | Medallion architecture (Bronze / Silver / Gold star schema) | Foundation for all questions |
| **3. SQL OLAP** | Five OLAP operations (Slice, Dice, Roll-Up, Drill-Down, Pivot), analytical views, and OLAP architecture justification | BQ1, BQ2, BQ3, BQ6, BQ9 |
| **4. Python EDA** | Exploratory data analysis and feature engineering | BQ2, BQ3, BQ4, BQ7 |
| **5. Data Mining** | Association rules, clustering (RFM) and classification | BQ5, BQ8, BQ9, BQ10 |
| **6. Dashboards** | Power BI and Streamlit dashboards, one per stakeholder | All questions, interactively |
| **7. Insights** | Business insights and recommendations | Resolution of the business problem |
