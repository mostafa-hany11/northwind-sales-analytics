"""
Builds dashboard/index.html: an interactive one-page sales dashboard.

The script reads the star-schema warehouse, prepares compact data tables and writes them
into an HTML template (dashboard/template.html). All filtering happens in the browser,
so the page works without a server (charts use Plotly from a CDN).

Run after the ETL:   python dashboard/build_dashboard.py
"""
import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE_DB = ROOT / "data" / "warehouse" / "northwind_dw.db"
TEMPLATE = ROOT / "dashboard" / "template.html"
OUTPUT = ROOT / "dashboard" / "index.html"

WINDOW_BUCKETS = ["0–6", "7–13", "14–20", "21–27", "28+"]   # same buckets as the ETL


def main() -> None:
    with sqlite3.connect(WAREHOUSE_DB) as dw:
        # One row per (order, category). Customers are counted by key, not by name:
        # two different customers share the name "IT" (see the data-quality report).: lets the page filter by category and still count
        # distinct orders and customers correctly.
        order_category = pd.read_sql_query("""
            SELECT f.order_id, d.year, d.month_number AS month, p.category,
                   c.country, c.customer_key AS customer, s.shipper_name AS shipper,
                   o.is_late, o.promised_window_sort - 1 AS window,
                   SUM(f.revenue) AS revenue
            FROM fact_sales f
            JOIN fact_orders  o ON o.order_id = f.order_id
            JOIN dim_date     d ON d.date_key = f.order_date_key
            JOIN dim_product  p ON p.product_key = f.product_key
            JOIN dim_customer c ON c.customer_key = f.customer_key
            JOIN dim_shipper  s ON s.shipper_key = f.shipper_key
            GROUP BY f.order_id, p.category""", dw)
        product_year = pd.read_sql_query("""
            SELECT d.year, p.product_name AS product, p.category, SUM(f.revenue) AS revenue
            FROM fact_sales f
            JOIN dim_date d    ON d.date_key = f.order_date_key
            JOIN dim_product p ON p.product_key = f.product_key
            GROUP BY d.year, p.product_key""", dw)

    # Encode text columns as indexes into lookup lists to keep the page small
    lookups = {}
    for col in ["category", "country", "shipper"]:
        values = sorted(order_category[col].unique())
        lookups[col] = values
        order_category[col] = order_category[col].map({v: i for i, v in enumerate(values)})
    products = sorted(product_year["product"].unique())
    product_year["product"] = product_year["product"].map({v: i for i, v in enumerate(products)})
    product_year["category"] = product_year["category"].map(
        {v: i for i, v in enumerate(lookups["category"])})

    data = {
        "lookups": {**lookups, "product": products, "window": WINDOW_BUCKETS},
        "orders": {
            "columns": ["order_id", "year", "month", "category", "country", "customer",
                        "shipper", "is_late", "window", "revenue"],
            "rows": order_category[["order_id", "year", "month", "category", "country", "customer",
                                    "shipper", "is_late", "window", "revenue"]]
                    .round({"revenue": 2}).values.tolist(),
        },
        "products": {
            "columns": ["year", "product", "category", "revenue"],
            "rows": product_year.round({"revenue": 2}).values.tolist(),
        },
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}  ({OUTPUT.stat().st_size / 1e6:.1f} MB, "
          f"{len(order_category):,} order-category rows)")


if __name__ == "__main__":
    main()
