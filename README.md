# Northwind Sales Analytics: from operational database to management decisions

An end-to-end business-intelligence project for a food trading company: a **Python ETL pipeline** moves three years of sales data (2020–2022, ~163,000 order lines) from the operational database into a **star-schema data warehouse**, **28 automated data-quality checks** test it, **SQL** answers 17 business questions, and an **interactive dashboard** presents the results. The warehouse is also exported as a **Power BI-ready model** with DAX measures. The project ends with a **management report** with concrete recommendations.

**▶ [Open the live interactive dashboard](https://mostafa-hany11.github.io/northwind-sales-analytics/)** (filters by year and category)

[![Dashboard](images/dashboard.png)](https://mostafa-hany11.github.io/northwind-sales-analytics/)

## The main finding
23 % of orders are delivered late. Comparing the three shipping companies shows almost no difference (22.7–23.5 %). The real cause is the **delivery date the company promises**: orders promised within a week are late 65 % of the time, orders promised four or more weeks ahead never are, while shipping always takes about 8 days. **Orders promised in under 14 days cause 89 % of all late deliveries.** The fix is in the order process, not in the choice of carrier.

![Late orders by promised delivery window](images/late_by_window.png)

## Key findings
- **Revenue 120.0 M**, stable: +6.4 % in 2021, −3.9 % in 2022. The decline comes from fewer orders (1,420 → 1,352); the average order value kept rising.
- **8 products flagged as "discontinued" still bring 16.8 % of revenue**, including the #2 and #3 best sellers: a master-data problem or a hidden revenue risk.
- **Product concentration:** 16 of 77 products bring half the revenue, and one wine (Côte de Blaye) brings 12.1 % on its own. **Customer concentration is low:** the top 10 customers bring only 13.9 %.
- **USA, France and Germany** bring 37.6 % of revenue; **Beverages** is the largest category (20.9 %).
- **Seasonality:** July, August and December are ~9 % above an average month, April ~15 % below.
- **Data quality:** no broken keys or invalid values, but two customer records named "IT" with no address look like test data in the live system.

Full write-up with recommendations: [docs/business_report.md](docs/business_report.md)

## Architecture

```mermaid
flowchart LR
    A[(Operational DB<br/>OLTP)] -->|Extract| B[Python ETL<br/>clean · rules · keys]
    B -->|Load| C[(Data warehouse<br/>star schema)]
    B --> Q[28 data-quality checks<br/>+ reconciliation]
    C --> D[SQL analysis]
    C --> E[HTML dashboard]
    C --> F[Power BI-ready export<br/>CSV + DAX measures]
    D --> G[Management report]
```

Star schema with two fact tables at different grain (`fact_sales` per order line, `fact_orders` per order) and five conformed dimensions (`dim_date`, `dim_customer`, `dim_product`, `dim_employee`, `dim_shipper`). Design decisions are explained in [docs/architecture.md](docs/architecture.md).

## Business questions

**On the operational database** ([sql/01_business_questions.sql](sql/01_business_questions.sql), [notebook 01](notebooks/01_sql_analysis.ipynb))
1. Headline KPIs · 2. Monthly trend · 3. Top 10 products · 4. Revenue by category · 5. Top 10 countries · 6. Top 10 customers · 7. Sales employees · 8. Late shipments by shipper · 9. Category growth year over year (CTE + `LAG()`)

**On the warehouse** ([sql/02_advanced_analysis.sql](sql/02_advanced_analysis.sql), [notebook 02](notebooks/02_warehouse_and_advanced_analysis.ipynb))
A1 Yearly KPIs with growth · A2 ABC / Pareto analysis of products · A3 RFM customer segmentation (`NTILE`) · A4 Root cause of late deliveries · A5 Shipper performance · A6 Discontinued products still selling · A7 Seasonality · A8 Customer concentration

## Skills shown
| Area | What |
|---|---|
| **Data modelling** | OLTP vs. OLAP, star schema, fact grain, surrogate keys, conformed and role-playing dimensions |
| **Data engineering** | ETL in Python/pandas, full reload, reconciliation against the source, CSV export for BI |
| **Data quality** | 28 rule-based checks (completeness, uniqueness, validity, consistency, referential integrity), written report |
| **SQL** | multi-table joins, aggregation, `CASE`, CTEs, window functions (`LAG`, `NTILE`, `ROW_NUMBER`, running `SUM`) |
| **BI & visualisation** | interactive web dashboard (Plotly, JavaScript) with filters, KPIs and year-over-year deltas; Power BI-ready export with DAX measures incl. time intelligence |
| **Business analysis** | KPI definition, Pareto/ABC, RFM, root-cause analysis, recommendations for management |

## Project structure
```
data/raw/            northwind.db – the operational source database (SQLite)
data/warehouse/      northwind_dw.db – star schema, built by the ETL (not in git, rebuild it)
etl/                 extract_transform_load.py · data_quality.py
sql/                 01_business_questions.sql · 02_advanced_analysis.sql
notebooks/           01 SQL on the source · 02 warehouse + advanced analysis
dashboard/           build_dashboard.py · template.html · index.html (live version linked above)
powerbi/             Power BI-ready export: data/ (star-schema CSVs) · dax_measures.txt · build guide
docs/                architecture · business report · data-quality report
images/              dashboard and chart images
output/              CSV results of notebook 01
```

## How to run
Requires Python 3.10+ with `pandas`, `matplotlib`, `jupyter` (e.g. Anaconda).
```bash
python etl/extract_transform_load.py   # build the warehouse (~6 s) and reconcile with the source
python etl/data_quality.py             # run the 28 checks, write docs/data_quality_report.md
python dashboard/build_dashboard.py    # build dashboard/index.html (published on the gh-pages branch)
jupyter notebook notebooks/            # open and run the notebooks
```
Optional: to rebuild the dashboard in Power BI, load the CSVs in `powerbi/data/` and the measures in [powerbi/dax_measures.txt](powerbi/dax_measures.txt); a step-by-step guide (Arabic) is in [powerbi/POWERBI_BUILD_GUIDE_AR.md](powerbi/POWERBI_BUILD_GUIDE_AR.md).

## Data
[Northwind](https://github.com/jpwhite3/northwind-SQLite3), the well-known Microsoft sample database of a food trading company, in an extended version with orders from 2012 to 2023. This project analyses the last three full years, 2020–2022: 4,148 orders, 162,787 order lines, 93 customers, 77 products.
Limits: part of the data is generated, so patterns are more even than in real company data; there are no costs (revenue, not profit); no discounts were given in 2020–2022.

## Author
Mostafa Ahmed
