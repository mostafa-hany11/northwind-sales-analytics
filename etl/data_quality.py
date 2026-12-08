"""
Data-quality checks on the source system and on the warehouse.

Every check is a SQL query that counts PROBLEM rows: 0 means the check passes.
Results are printed and written to docs/data_quality_report.md.

Run after the ETL:   python etl/data_quality.py
"""
import sqlite3
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DB = ROOT / "data" / "raw" / "northwind.db"
WAREHOUSE_DB = ROOT / "data" / "warehouse" / "northwind_dw.db"
REPORT = ROOT / "docs" / "data_quality_report.md"

SCOPE = "o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'"

# (dimension, description, SQL returning the number of problem rows, severity if it fails)
SOURCE_CHECKS = [
    ("Completeness", "Orders without a customer",
     f"SELECT COUNT(*) FROM Orders o WHERE o.CustomerID IS NULL AND {SCOPE}", "error"),
    ("Completeness", "Orders not yet shipped (no ShippedDate)",
     f"SELECT COUNT(*) FROM Orders o WHERE o.ShippedDate IS NULL AND {SCOPE}", "info"),
    ("Completeness", "Customers without a country",
     "SELECT COUNT(*) FROM Customers WHERE Country IS NULL", "warning"),
    ("Completeness", "Customers without a region",
     "SELECT COUNT(*) FROM Customers WHERE Region IS NULL", "warning"),
    ("Uniqueness", "Customers sharing the same company name",
     "SELECT COUNT(*) FROM Customers WHERE CompanyName IN "
     "(SELECT CompanyName FROM Customers GROUP BY CompanyName HAVING COUNT(*) > 1)", "warning"),
    ("Validity", "Customer IDs with leading or trailing spaces",
     "SELECT COUNT(*) FROM Customers WHERE CustomerID <> TRIM(CustomerID)", "warning"),
    ("Uniqueness", "Duplicate order lines (same order + product)",
     "SELECT COUNT(*) FROM (SELECT OrderID, ProductID FROM [Order Details] "
     "GROUP BY OrderID, ProductID HAVING COUNT(*) > 1)", "error"),
    ("Referential integrity", "Orders pointing to a missing customer",
     "SELECT COUNT(*) FROM Orders o LEFT JOIN Customers c ON c.CustomerID = o.CustomerID "
     "WHERE c.CustomerID IS NULL", "error"),
    ("Referential integrity", "Orders pointing to a missing employee",
     "SELECT COUNT(*) FROM Orders o LEFT JOIN Employees e ON e.EmployeeID = o.EmployeeID "
     "WHERE e.EmployeeID IS NULL", "error"),
    ("Referential integrity", "Orders pointing to a missing shipper",
     "SELECT COUNT(*) FROM Orders o LEFT JOIN Shippers s ON s.ShipperID = o.ShipVia "
     "WHERE s.ShipperID IS NULL", "error"),
    ("Referential integrity", "Order lines pointing to a missing product",
     "SELECT COUNT(*) FROM [Order Details] od LEFT JOIN Products p ON p.ProductID = od.ProductID "
     "WHERE p.ProductID IS NULL", "error"),
    ("Referential integrity", "Order lines pointing to a missing order",
     "SELECT COUNT(*) FROM [Order Details] od LEFT JOIN Orders o ON o.OrderID = od.OrderID "
     "WHERE o.OrderID IS NULL", "error"),
    ("Validity", "Order lines with quantity <= 0",
     "SELECT COUNT(*) FROM [Order Details] WHERE Quantity <= 0", "error"),
    ("Validity", "Order lines with unit price <= 0",
     "SELECT COUNT(*) FROM [Order Details] WHERE UnitPrice <= 0", "error"),
    ("Validity", "Order lines with discount outside 0–100 %",
     "SELECT COUNT(*) FROM [Order Details] WHERE Discount < 0 OR Discount > 1", "error"),
    ("Consistency", "Orders shipped before they were placed",
     f"SELECT COUNT(*) FROM Orders o WHERE o.ShippedDate < o.OrderDate AND {SCOPE}", "error"),
    ("Consistency", "Orders due before they were placed",
     f"SELECT COUNT(*) FROM Orders o WHERE o.RequiredDate < o.OrderDate AND {SCOPE}", "error"),
    ("Consistency", "Order lines sold at a price different from the product list price",
     "SELECT COUNT(*) FROM [Order Details] od JOIN Products p ON p.ProductID = od.ProductID "
     "WHERE od.UnitPrice <> p.UnitPrice", "info"),
    ("Consistency", "Late by timestamp but on time by calendar day (rule decision)",
     f"SELECT COUNT(*) FROM Orders o WHERE {SCOPE} AND o.ShippedDate > o.RequiredDate "
     "AND date(o.ShippedDate) <= date(o.RequiredDate)", "info"),
]

WAREHOUSE_CHECKS = [
    ("Referential integrity", "fact_sales rows with no matching product",
     "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_product d USING (product_key) "
     "WHERE d.product_key IS NULL", "error"),
    ("Referential integrity", "fact_sales rows with no matching customer",
     "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer d USING (customer_key) "
     "WHERE d.customer_key IS NULL", "error"),
    ("Referential integrity", "fact_sales rows with no matching order date",
     "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_date d ON d.date_key = f.order_date_key "
     "WHERE d.date_key IS NULL", "error"),
    ("Referential integrity", "fact_orders rows whose shipped date is missing in dim_date",
     "SELECT COUNT(*) FROM fact_orders f LEFT JOIN dim_date d ON d.date_key = f.shipped_date_key "
     "WHERE f.shipped_date_key IS NOT NULL AND d.date_key IS NULL", "error"),
    ("Referential integrity", "fact_sales lines whose order is missing in fact_orders",
     "SELECT COUNT(*) FROM fact_sales f LEFT JOIN fact_orders o USING (order_id) "
     "WHERE o.order_id IS NULL", "error"),
    ("Uniqueness", "Duplicate surrogate keys in dim_customer",
     "SELECT COUNT(*) - COUNT(DISTINCT customer_key) FROM dim_customer", "error"),
    ("Validity", "Negative revenue",
     "SELECT COUNT(*) FROM fact_sales WHERE revenue < 0", "error"),
    ("Consistency", "gross_amount <> revenue + discount_amount (more than 1 cent)",
     "SELECT COUNT(*) FROM fact_sales WHERE ABS(gross_amount - revenue - discount_amount) > 0.011",
     "error"),
    ("Completeness", "Customers stored as 'Unknown' country",
     "SELECT COUNT(*) FROM dim_customer WHERE country = 'Unknown'", "info"),
]

HANDLING = {
    "Customers without a country": "Shown as `Unknown` in `dim_customer`; their sales are kept.",
    "Customers without a region": "Shown as `Unknown` in `dim_customer`.",
    "Customers sharing the same company name":
        "The 2 customers are `Val2 ` and `VALON`, both named \"IT\", with no address. They look like "
        "**test records in the live system**. They have real orders, so they are kept (as country "
        "`Unknown`) and always counted by key, never by name. To clarify with the data owner.",
    "Customer IDs with leading or trailing spaces":
        "`Val2 ` has a trailing space. Joins still work because the ID is used exactly as stored; "
        "a fix belongs in the source system (input validation).",
    "Order lines sold at a price different from the product list price":
        "Expected: the list price changes over time. Revenue always uses the price on the order line.",
    "Late by timestamp but on time by calendar day (rule decision)":
        "Business rule: an order is late only if it ships on a **later calendar day** than "
        "required. These orders count as on time.",
    "Customers stored as 'Unknown' country": "Result of the rule above.",
}


def run_checks(db: Path, checks) -> list[tuple]:
    results = []
    with sqlite3.connect(db) as conn:
        for dimension, description, sql, severity in checks:
            problems = conn.execute(sql).fetchone()[0]
            status = "PASS" if problems == 0 else ("FAIL" if severity == "error" else severity.upper())
            results.append((dimension, description, problems, status))
    return results


def to_markdown(title: str, results: list[tuple]) -> str:
    lines = [f"### {title}", "", "| Dimension | Check | Rows found | Result | How it is handled |",
             "|---|---|---:|---|---|"]
    for dimension, description, problems, status in results:
        handling = HANDLING.get(description, "") if problems else ""
        lines.append(f"| {dimension} | {description} | {problems:,} | {status} | {handling} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    source = run_checks(SOURCE_DB, SOURCE_CHECKS)
    warehouse = run_checks(WAREHOUSE_DB, WAREHOUSE_CHECKS)

    for title, results in [("SOURCE", source), ("WAREHOUSE", warehouse)]:
        print(f"\n{title}")
        for dimension, description, problems, status in results:
            print(f"  [{status:<7}] {description:<70} {problems:>7,}")

    failures = [r for r in source + warehouse if r[3] == "FAIL"]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(
        "# Data quality report\n\n"
        f"Generated by `etl/data_quality.py` on {date.today():%Y-%m-%d}. "
        "Each check counts problem rows, so **0 = pass**. "
        "`WARNING` and `INFO` rows are known issues with a documented rule, not errors.\n\n"
        f"**Result: {len(failures)} failed checks.**\n\n"
        + to_markdown("Source system (data/raw/northwind.db)", source) + "\n"
        + to_markdown("Data warehouse (data/warehouse/northwind_dw.db)", warehouse),
        encoding="utf-8")
    print(f"\n{len(failures)} failed checks. Report: {REPORT.relative_to(ROOT)}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
