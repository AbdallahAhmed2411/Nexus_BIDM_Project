

<h1 align="center">ASOS Online Retail Analytics</h1>
<p align="center"><b>End-to-end Business Intelligence & Data Mining solution</b><br>
SQL Server Data Warehouse (Medallion) · OLAP · Python Data Mining · Power BI · Streamlit</p>

<p align="center">
  <img src="https://img.shields.io/badge/SQL%20Server-T--SQL-CC2927?logo=microsoftsqlserver&logoColor=white" alt="SQL Server">
  <img src="https://img.shields.io/badge/Power%20BI-DAX-F2C811?logo=powerbi&logoColor=black" alt="Power BI">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Streamlit-Plotly-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
</p>

---

## Business Problem

While management recognizes that the company is growing, there is no unified, clear visibility to answer key operational questions, leaving decisions to be driven by intuition rather than data:

* **True Revenue Drivers:** It is unclear which specific categories and products generate the highest net revenue (after accounting for cancellations and returns).
* **Returns & Unmeasured Discounts:** High return rates are eroding a significant portion of sales, while discounts are being applied without measuring their actual impact on profitability.
* **Lack of Segmentation & Breakdowns:** There is no clear customer segmentation based on lifetime value, nor any comparative performance tracking across countries, devices, and payment methods.

### Project Objective

Build a Business Intelligence and Data Mining solution that gives leadership a clear view of **sales, returns and customers**, and turns it into data-driven strategic recommendations to **increase Net Revenue and reduce return-related losses**.

The solution uses a **SQL Server data warehouse** and **OLAP** analysis for the foundation, **Python data mining** (association rules, customer clustering, return prediction) for deeper answers, and **Power BI** and **Streamlit** dashboards to deliver the results to decision makers.

> The full list of business questions, stakeholders, KPIs and business rules is documented in [`docs/01_Business_Context_and_KPIs.md`](docs/01_Business_Context_and_KPIs.md).

---

## Project at a Glance

| | |
|---|---|
| **Company (simulated)** | ASOS: online fashion and beauty retailer (UK) |
| **Period** | 2024-01-01 to 2025-12-31 |
| **Currency** | GBP (£) |
| **Dataset** | 16,796 raw order lines (16,646 after cleaning), 17 raw columns |
| **Scale** | 3,000 customers · 144 products · 6 categories · 18 sub-categories · 8 countries |
| **Grain** | One row = one product within one order |
| **Stack** | SQL Server (T-SQL) · Python (pandas, scikit-learn, mlxtend, Plotly) · Power BI (DAX) · Streamlit |

---

## Solution Architecture
<p align="center">
  <img src="docs/images/Data_Analytics_Architecture_Dark.png" alt="Project flowchart: from business understanding to strategic recommendations" width="100%">
</p>

### High-Level Architecture

<p align="center">
  <img src="docs/images/high_level_architecture.png" alt="High level architecture: source, bronze, silver, gold, consumers" width="100%">
</p>

The raw orders file is loaded into a **Medallion** warehouse:

| Layer | Object | Purpose |
|---|---|---|
| **Bronze** | `bronze.orders_raw` | Exact copy of the CSV file (all text) plus audit columns. No cleaning. |
| **Silver** | `silver.orders_clean` | Typed, de-duplicated and standardized data, with calculated columns. |
| **Gold** | Star schema | Business-ready model: one fact table and five dimensions. |

### Data Flow (Lineage)

<p align="center">
  <img src="docs/images/data_flow.png" alt="Data lineage from source file through Bronze and Silver to Gold" width="100%">
</p>

### Star Schema (Gold Layer)

<p align="center">
  <img src="docs/images/star_schema.png" alt="Gold layer star schema: fact_sales with dim_date, dim_customer, dim_product, dim_payment and dim_device" width="100%">
</p>

| Table | Type | Description |
|---|---|---|
| `gold.fact_sales` | Fact | One row per order line: quantities, prices, discounts, status and calculated amounts |
| `gold.dim_date` | Dimension | Calendar with Year, Quarter, Month, Day hierarchy |
| `gold.dim_customer` | Dimension | One row per customer: gender, age, age group, country |
| `gold.dim_product` | Dimension | Category, Sub-Category, Product hierarchy |
| `gold.dim_payment` | Dimension | Payment methods |
| `gold.dim_device` | Dimension | Order channels (Mobile App, Mobile Web, Desktop) |

### Calculated Columns and Measures

| Item | Definition | Layer |
|---|---|---|
| `gross_amount` | `unit_price × quantity` | Silver / Gold |
| `discount_amount` | `gross_amount × discount_pct ÷ 100` | Silver / Gold |
| `net_amount` | `gross_amount − discount_amount` | Silver / Gold |
| `age_group` | 18-24, 25-34, 35-44, 45+, Unknown | Silver / `dim_customer` |
| `discount_band` | No Discount, Low (10-20), Medium (25-30), High (40-50) | Silver / Gold |
| `is_discounted` / `is_returned` | Flags used for discount analysis and as the classification target | Silver / Gold |
| Time attributes | `order_year`, `order_quarter`, `order_month`, `order_day` | Silver / `dim_date` |
| **KPI measures** | Net Revenue, AOV, Return Rate, Discount Rate, Repeat Customer Rate and more | Power BI (DAX) |

> **Revenue rule:** all revenue KPIs are calculated on **Delivered** lines only. **Return Rate = Returned ÷ (Delivered + Returned)**; cancelled lines are excluded.
> All DAX measures are documented in [`powerbi/powerbidax_measures.docx`](powerbi/powerbidax_measures.docx).

---

## Analysis & Data Mining

| Technique | Question answered | Output |
|---|---|---|
| **OLAP** (Slice, Dice, Roll-Up, Drill-Down, Pivot), **ROLAP** architecture | How do sales, returns and customers behave across time, product, country and channel? | [`sql/02_olap/`](sql/02_olap/) |
| **Exploratory Data Analysis** | What drives returns, discounts and seasonality? | [`notebooks/`](notebooks/) |
| **Association Rules** | Which products are bought together? | [`ml_outputs/association_rules.csv`](ml_outputs/) |
| **Clustering (RFM, K-Means)** | Who are our customer segments and how valuable is each? | [`ml_outputs/customer_segments.csv`](ml_outputs/) |
| **Classification** | Which order lines are likely to be returned? | [`ml_outputs/return_predictions.csv`](ml_outputs/) |

---

## Dashboards

### Power BI

A Home Page plus two dashboards, each built for one stakeholder, on top of the Gold star schema.

**Home Page**

<p align="center">
  <img src="powerbi/screenshots/powerbi_screenshots_home_page.png" alt="Power BI dashboard: Home Page" width="100%">
</p>

**Merchandising & Returns**

<p align="center">
  <img src="powerbi/screenshots/powerbi_screenshots_merchandising_returns.png" alt="Power BI dashboard: Merchandising and Returns" width="100%">
</p>

**Customer & Market**

<p align="center">
  <img src="powerbi/screenshots/powerbi_screenshots_customer_market.png" alt="Power BI dashboard: Customer and Market" width="100%">
</p>

### Python (Streamlit): Nexus Dashboard

Interactive ASOS Online Retail analytics dashboard built with Streamlit and Plotly, with dynamic filters and KPI cards. It has five modules: Merchandising & Returns, Customer & Market, Association Rules, RFM Segmentation and Return Prediction.

Live app: [nexusdashboardproject.streamlit.app](https://nexusdashboardproject.streamlit.app/)

#### Home

<p align="center"><img src="python_dashboard/screenshots/Home.png" width="75%"></p>

#### Merchandising & Returns

<p align="center"><img src="python_dashboard/screenshots/Merchandising___Returns.png" width="100%"></p>

#### Association Rules

<p align="center"><img src="python_dashboard/screenshots/Association_Rules.png" width="100%"></p>

---

## Insights & Recommendations

Detailed findings, each linked to the business problem above:

| Report | Stage | File |
|---|---|---|
| Data warehouse & data quality | 2 | [`reports/Data_Warehouse_and_DQ_Report.docx`](reports/Data_Warehouse_and_DQ_Report.docx) |
| OLAP insights, ROLAP architecture & recommendations | 3 | [`reports/OLAP_Insights_Report.docx`](reports/OLAP_Insights_Report.docx) |
| Data mining model evaluation | 5 | [`reports/Business_Insights_and_Recommendations.docx`](reports/Business_Insights_and_Recommendations.docx ),(Model_Evaluation_Report.docx ) |
| Power BI & dashboards insights and recommendations | 6 | [`reports/PowerBI_Insights_Report.docx`](reports/PowerBI_Insights_Report.docx) |
| Consolidated business insights & recommendations | 7 | [`Team_Insights_and_Recommendations_Report.docx`](Team_Insights_and_Recommendations_Report.docx) |

---

## Repository Structure

```
Nexus_BIDM_Project/
├── README.md
├── data/
│   ├── raw/                 Data_Raw_ASOS_Style_Orders.csv (raw orders, input of the Bronze layer)
│   └── processed/           Cleaned data and feature files used by the notebooks
├── docs/
│   ├── 01_Business_Context_and_KPIs.md / .docx    Stage 1
│   ├── Data_Dictionary.md / .docx
│   ├── images/              Architecture, data flow and star schema diagrams
│   └── presentation/        Slides for the live demonstration
├── sql/
│   ├── 01_warehouse/        Stage 2: Bronze, Silver, Gold scripts
│   └── 02_olap/             Stage 3: OLAP queries and dashboard views
├── notebooks/               Stages 4-5: EDA, association rules, clustering, classification
├── ml_outputs/              Model outputs consumed by the dashboards
├── powerbi/                 Stage 6: .pbix, DAX measures, screenshots
├── streamlit_app/           Stage 6: Python dashboard (app.py, requirements.txt, screenshots)
└── reports/                 Stages 2-7: quality, OLAP, models, Power BI, final insights
```

---

## Project Stages & Deliverables

| Stage | Deliverable | Location |
|---|---|---|
| 1. Business problem | Context, stakeholders, questions, KPIs | [`docs/`](docs/) |
| 2. Data warehouse & ETL | Bronze, Silver, Gold scripts · quality report · diagrams | [`sql/01_warehouse/`](sql/01_warehouse/) · [`reports/`](reports/) |
| 3. OLAP | Five OLAP operations & architecture rationale | [`sql/02_olap/`](sql/02_olap/) |
| 4. Python analysis | EDA and feature engineering | [`notebooks/01_EDA.ipynb`](notebooks/01_EDA.ipynb) |
| 5. Data mining | Association · Clustering · Classification | [`notebooks/`](notebooks/) · [`ml_outputs/`](ml_outputs/) |
| 6. Dashboards | Power BI report and Streamlit app | [`powerbi/`](powerbi/) · [`streamlit_app/`](streamlit_app/) · [`reports/`](reports/) |
| 7. Insights | Business insights and recommendations | [`reports/`](reports/) |(reports/Team_Insights_and_Recommendations_Report.docx) |
| Live demo | Walkthrough of architecture, models, dashboards and findings | [`docs/presentation/`](docs/presentation/) |

---

## How to Reproduce

1. **Warehouse (SQL Server).** Run in order: `sql/01_warehouse/01_bronze.sql`, `02_silver.sql`, `03_gold.sql`. Point the CSV path in the Bronze script to `data/raw/Data_Raw_ASOS_Style_Orders.csv`. Expected: 16,796 Bronze rows → 16,646 Silver rows → 16,646 `fact_sales` rows.
2. **OLAP.** Run the scripts in `sql/02_olap/`.
3. **Notebooks.** `pip install -r notebooks/requirements.txt`, then run `01_EDA` to `04_Classification_Returns` in order. Input is `data/raw/Data_Raw_ASOS_Style_Orders.csv`; cleaned and feature files are in `data/processed/`, model outputs in `ml_outputs/`. Set the file paths at the top of each notebook to these folders.
4. **Power BI.** Open `powerbi/ASOS_BIDM_Dashboard.pbix` and point the data source to your SQL Server instance.
5. **Streamlit.** `pip install -r streamlit_app/requirements.txt`, then `streamlit run streamlit_app/Home.py`.

---

## Team

| Track | Responsibility | Members |
|---|---|---|
| SQL Data Warehouse | Bronze, Silver, Gold layers and data-quality report | _Mohamed Eid Abdul Karim,Rwan Harby Radwan Mohamed,Abdelrahman Mohamed Elsayed Mahmoud,Ismail Samir Elsayed Hassan_ |
| EDA & Data Mining | EDA, association rules, clustering, classification | _Shahd Mohamed Mohamed Awad,Roaa Amin Ebrahim Elsayed,Khadija Raeid Abdelrahman Abouelhossein_ |
| SQL Queries & OLAP | OLAP operations & insights | _Mariam Mohamed Abdelrazek Abdelsamea,Salma Tarek Mohy Eldin Mohamed_ |
| Power BI | Dashboards, DAX measures, insights | _Shahd Mohamed Ali Abd Elhamed,Nerin Mahmoud Ahmed Maysra,Ismail Samir Elsayed Hassan_ |
| Python Dashboard | Streamlit application | _Abdallah Ahmed Badry Attia,Omar Talal Qubaisi Darwish_ |

*Faculty of Business · Management Information Systems · Business Intelligence & Data Mining.*
