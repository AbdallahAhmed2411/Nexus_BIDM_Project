# 🛍️ ASOS Online Retail Analytics — End-to-End BIDM Capstone Project

An end-to-end Business Intelligence and Data Mining (BIDM) solution analyzing **ASOS online retail operations** (`2024-01-01` to `2025-12-31`, currency: **GBP £**). The project transforms raw transactional order lines into a governed **Medallion Data Warehouse (SQL Server)**, executes multi-dimensional **OLAP analytics**, builds predictive **Data Mining models (Python)**, and delivers interactive **Power BI dashboard** & **Python dashboard**  alongside **Executive Business Recommendations**.

---

## 🎯 Business Context 
*While management recognizes that the company is growing, there is no unified, clear visibility to answer key operational questions, leaving decisions to be driven by intuition rather than data:

**True Revenue Drivers: It is unclear which specific categories and products generate the highest net revenue (after accounting for cancellations and returns).

**Returns & Unmeasured Discounts: High return rates are eroding a significant portion of sales, while discounts are being applied without measuring their actual impact on profitability.

**Lack of Segmentation & Breakdowns: There is no clear customer segmentation based on lifetime value, nor any comparative performance tracking across countries, devices, and payment methods.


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
