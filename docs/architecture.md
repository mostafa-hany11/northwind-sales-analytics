# Architecture

The project copies the way a company's BI team works: data flows from the **operational system** (where orders are entered) through an **ETL pipeline** into a **data warehouse**, and reports and dashboards read only from the warehouse.

```mermaid
flowchart LR
    A[(Operational DB<br/>OLTP · SQLite<br/>8 source tables)] -->|Extract| B[ETL · Python / pandas<br/>clean · business rules ·<br/>surrogate keys]
    B -->|Load| C[(Data warehouse<br/>OLAP · star schema<br/>2 facts · 5 dimensions)]
    B --> Q[Data-quality checks<br/>28 checks + reconciliation]
    C --> D[SQL analysis<br/>notebooks 01 & 02]
    C --> E[HTML dashboard<br/>Plotly]
    C -->|CSV export| F[Power BI-ready model<br/>DAX measures]
    D --> G[Business report &<br/>recommendations]
```

## Why not report directly on the operational database?

| | Operational DB (OLTP) | Data warehouse (OLAP) |
|---|---|---|
| Purpose | Run the business: enter and change orders | Analyse the business: read and aggregate |
| Model | Normalised (many small tables, no duplication) | Star schema (few wide tables, easy joins) |
| Typical query | "Insert order 11086" | "Revenue by country and year" |
| Who uses it | Order entry, warehouse staff | Management, analysts, dashboards |

Heavy reports on the operational system would slow it down, and every analyst would have to repeat the same joins and business rules. The warehouse does that **once**, in one place.

## Star schema

```mermaid
erDiagram
    dim_date     ||--o{ fact_sales  : "order date"
    dim_customer ||--o{ fact_sales  : ""
    dim_product  ||--o{ fact_sales  : ""
    dim_employee ||--o{ fact_sales  : ""
    dim_shipper  ||--o{ fact_sales  : ""
    dim_date     ||--o{ fact_orders : "order / required / shipped date"
    dim_customer ||--o{ fact_orders : ""
    dim_employee ||--o{ fact_orders : ""
    dim_shipper  ||--o{ fact_orders : ""

    fact_sales {
        int sales_line_id PK
        int order_id
        int order_date_key FK
        int customer_key FK
        int product_key FK
        int employee_key FK
        int shipper_key FK
        int quantity
        real unit_price
        real discount
        real gross_amount
        real discount_amount
        real revenue
    }
    fact_orders {
        int order_id PK
        int order_date_key FK
        int required_date_key FK
        int shipped_date_key FK
        int customer_key FK
        int employee_key FK
        int shipper_key FK
        real freight
        int days_to_ship
        int is_late
        int promised_days
        text promised_window
    }
    dim_date {
        int date_key PK
        date date
        int year
        text quarter
        int month_number
        text year_month
        text weekday
    }
    dim_customer {
        int customer_key PK
        text customer_id
        text customer_name
        text country
        text region
    }
    dim_product {
        int product_key PK
        int product_id
        text product_name
        text category
        text supplier
        int discontinued
    }
    dim_employee {
        int employee_key PK
        text employee_name
        text title
        text manager
    }
    dim_shipper {
        int shipper_key PK
        text shipper_name
    }
```

## Design decisions

| Decision | Why |
|---|---|
| **Two fact tables with different grain**: `fact_sales` (order line) and `fact_orders` (order) | Revenue belongs to a product line; freight, delivery time and "late" belong to the whole order. Putting freight on every line would count it many times. |
| **Facts are not joined to each other**; they share *conformed dimensions* | Avoids ambiguous filter paths in Power BI. Both facts can still be analysed by customer, date, shipper. |
| **Surrogate keys** (`customer_key`, …) instead of source IDs | The warehouse does not depend on the IDs of the source system (they can change, be reused, or contain errors such as the trailing space in `Val2 `). |
| **`dim_date` as a role-playing dimension** (order, required and shipped date) | One calendar table for all dates; Power BI time intelligence needs it. |
| **Business rules applied once in the ETL**: revenue formula, *late* definition, `Unknown` for missing country, promised-window buckets | Every report uses the same definitions, so numbers always match. |
| **Full reload** on each run, then **reconciliation** with the source | Simple and safe for this data size (~6 s). The pipeline stops if the warehouse totals differ from the source. |
| **Scope 2020–2022** as a parameter | The last three full years; 2023 is incomplete. Change `START_DATE` / `END_DATE` to load more. |
