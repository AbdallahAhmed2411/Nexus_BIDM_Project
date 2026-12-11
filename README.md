# 🛍️ ASOS Online Retail Analytics — End-to-End BIDM Capstone Project

An end-to-end Business Intelligence and Data Mining (BIDM) solution analyzing **ASOS online retail operations** (`2024-01-01` to `2025-12-31`, currency: **GBP £**). The project transforms raw transactional order lines into a governed **Medallion Data Warehouse (SQL Server)**, executes multi-dimensional **OLAP analytics**, builds predictive **Data Mining models (Python)**, and delivers interactive **Power BI dashboard** & **Python dashboard**  alongside **Executive Business Recommendations**.

---

## 🎯 Business Context & Stakeholders
The analytical framework is designed to answer **10 Core Business Questions (BQ1–BQ10)** for two primary executive stakeholders:
* **Sophie Bennett (Head of Merchandising & Operations — BQ1 to BQ5):** Focuses on revenue trends, category/sub-category performance, return loss mitigation, discount effectiveness, and market basket cross-selling.
* **Marcus Hale (Head of Customer Experience & Growth — BQ6 to BQ9):** Focuses on geographic market performance (AOV & revenue per customer), demographic segmentation, device/payment preferences, and RFM customer retention.
* **Joint Strategic Initiative (BQ10):** Predictive Return Risk Modeling to flag high-risk order lines prior to fulfillment.

---

## 🏛️ Solution Architecture & Repository Structure

```text
├── 01_Business_Context_and_Data_Dictionary/   # Business rules, KPI formulas, and schema dictionary
├── 02_Data_Warehouse_SQL/                     # T-SQL Medallion ETL (Bronze -> Silver -> Gold Star Schema) & DQ Logs
├── 03_OLAP_and_Views_SQL/                       # OLAP queries (Slice, Dice, Roll-up, Drill-down, Pivot) & Additive BI Views
├── 04_EDA_and_Data_Mining/                      # Python EDA, Association Rules, RFM Clustering & Return Classification
├── 05_PowerBI_Dashboard/                        # Interactive Power BI report (.pbix), DAX measures & visual documentation
├── 06_Streamlit_App/                            # Interactive Python web dashboard (if applicable)
└── 07_Executive_Insights_and_Recommendations/   # Final consolidated executive report answering BQ1–BQ10
