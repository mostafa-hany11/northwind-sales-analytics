"""
Northwind ETL: operational database (OLTP)  ->  star-schema data warehouse (OLAP)

    Extract   read the source tables from data/raw/northwind.db
    Transform clean the data, apply business rules, build dimensions with surrogate keys
    Load      write the star schema to data/warehouse/northwind_dw.db and CSV copies for Power BI

Run from the project folder:   python etl/extract_transform_load.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DB = ROOT / "data" / "raw" / "northwind.db"
WAREHOUSE_DB = ROOT / "data" / "warehouse" / "northwind_dw.db"
POWERBI_DIR = ROOT / "powerbi" / "data"

# Scope of the analysis (end date is exclusive)
START_DATE = "2020-01-01"
END_DATE = "2023-01-01"

# Buckets for the promised delivery window (days between order and required date)
PROMISED_WINDOWS = ["0–6 days", "7–13 days", "14–20 days", "21–27 days", "28+ days"]


# --------------------------------------------------------------------------- extract
def extract(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """Read only the source tables and rows that the warehouse needs."""
    tables = {
        "orders": f"""SELECT * FROM Orders
                      WHERE OrderDate >= '{START_DATE}' AND OrderDate < '{END_DATE}'""",
        "order_details": f"""SELECT od.* FROM [Order Details] od
                             JOIN Orders o ON o.OrderID = od.OrderID
                             WHERE o.OrderDate >= '{START_DATE}' AND o.OrderDate < '{END_DATE}'""",
        "customers": "SELECT * FROM Customers",
        "products": "SELECT * FROM Products",
        "categories": "SELECT CategoryID, CategoryName, Description FROM Categories",
        "suppliers": "SELECT * FROM Suppliers",
        "employees": "SELECT * FROM Employees",
        "shippers": "SELECT * FROM Shippers",
    }
    return {name: pd.read_sql_query(sql, conn) for name, sql in tables.items()}


# --------------------------------------------------------------------------- transform
def add_surrogate_key(df: pd.DataFrame, key_name: str) -> pd.DataFrame:
    """Add a warehouse-owned integer key (1, 2, 3, ...) as the first column."""
    df = df.reset_index(drop=True)
    df.insert(0, key_name, df.index + 1)
    return df


def build_dim_date(start: str, end: str) -> pd.DataFrame:
    """One row per calendar day. Covers order, required and shipped dates."""
    days = pd.date_range(start, end, freq="D")
    return pd.DataFrame({
        "date_key": days.strftime("%Y%m%d").astype(int),   # e.g. 20210315
        "date": days.date,
        "year": days.year,
        "quarter": "Q" + days.quarter.astype(str),
        "month_number": days.month,
        "month_name": days.strftime("%b"),
        "year_month": days.strftime("%Y-%m"),
        "weekday": days.strftime("%a"),
        "is_weekend": (days.weekday >= 5).astype(int),
    })


def build_dim_customer(customers: pd.DataFrame) -> pd.DataFrame:
    dim = customers.rename(columns={
        "CustomerID": "customer_id", "CompanyName": "customer_name",
        "City": "city", "Country": "country", "Region": "region",
    })[["customer_id", "customer_name", "city", "country", "region"]].copy()
    # Business rule: missing geography is shown as 'Unknown', never dropped
    dim[["city", "country", "region"]] = dim[["city", "country", "region"]].fillna("Unknown")
    return add_surrogate_key(dim.sort_values("customer_id"), "customer_key")


def build_dim_product(products, categories, suppliers) -> pd.DataFrame:
    dim = (products
           .merge(categories, on="CategoryID", how="left")
           .merge(suppliers[["SupplierID", "CompanyName", "Country"]], on="SupplierID", how="left"))
    dim = dim.rename(columns={
        "ProductID": "product_id", "ProductName": "product_name", "CategoryName": "category",
        "CompanyName": "supplier", "Country": "supplier_country",
        "UnitPrice": "list_price", "Discontinued": "discontinued",
    })[["product_id", "product_name", "category", "supplier", "supplier_country",
        "list_price", "discontinued"]]
    dim["discontinued"] = dim["discontinued"].astype(int)
    return add_surrogate_key(dim.sort_values("product_id"), "product_key")


def build_dim_employee(employees: pd.DataFrame) -> pd.DataFrame:
    emp = employees.copy()
    emp["employee_name"] = emp["FirstName"] + " " + emp["LastName"]
    managers = emp.set_index("EmployeeID")["employee_name"]
    emp["manager"] = emp["ReportsTo"].map(managers).fillna("(none)")
    dim = emp.rename(columns={"EmployeeID": "employee_id", "Title": "title",
                              "City": "city", "Country": "country"})
    dim = dim[["employee_id", "employee_name", "title", "manager", "city", "country"]]
    return add_surrogate_key(dim.sort_values("employee_id"), "employee_key")


def build_dim_shipper(shippers: pd.DataFrame) -> pd.DataFrame:
    dim = shippers.rename(columns={"ShipperID": "shipper_id", "CompanyName": "shipper_name"})
    return add_surrogate_key(dim[["shipper_id", "shipper_name"]].sort_values("shipper_id"), "shipper_key")


def to_date_key(timestamps: pd.Series) -> pd.Series:
    """'2021-03-15 14:22:05'  ->  20210315"""
    return pd.to_datetime(timestamps).dt.strftime("%Y%m%d").astype(int)


def build_fact_orders(orders, dims) -> pd.DataFrame:
    """Grain: one row per order (order header). Holds delivery and freight facts."""
    o = orders.copy()
    order_ts = pd.to_datetime(o["OrderDate"])
    required_ts = pd.to_datetime(o["RequiredDate"])
    shipped_ts = pd.to_datetime(o["ShippedDate"])

    fact = pd.DataFrame({
        "order_id": o["OrderID"],
        "order_date_key": to_date_key(o["OrderDate"]),
        "required_date_key": to_date_key(o["RequiredDate"]),
        "shipped_date_key": to_date_key(o["ShippedDate"]),
        "customer_id": o["CustomerID"],
        "employee_id": o["EmployeeID"],
        "shipper_id": o["ShipVia"],
        "freight": o["Freight"].round(2),
        # Lead time in whole calendar days between order and shipment
        "days_to_ship": (shipped_ts.dt.normalize() - order_ts.dt.normalize()).dt.days,
        # Business rule: late = shipped on a later calendar day than the required date
        "is_late": (shipped_ts.dt.normalize() > required_ts.dt.normalize()).astype(int),
        # Days the company promised the customer (order date -> required date)
        "promised_days": (required_ts.dt.normalize() - order_ts.dt.normalize()).dt.days,
    })
    buckets = pd.cut(fact["promised_days"], [-1, 6, 13, 20, 27, 10_000], labels=False)
    fact["promised_window_sort"] = buckets + 1
    fact["promised_window"] = buckets.map(dict(enumerate(PROMISED_WINDOWS)))
    fact = (fact
            .merge(dims["dim_customer"][["customer_id", "customer_key"]], on="customer_id", how="left")
            .merge(dims["dim_employee"][["employee_id", "employee_key"]], on="employee_id", how="left")
            .merge(dims["dim_shipper"][["shipper_id", "shipper_key"]], on="shipper_id", how="left"))
    return fact[["order_id", "order_date_key", "required_date_key", "shipped_date_key",
                 "customer_key", "employee_key", "shipper_key",
                 "freight", "days_to_ship", "is_late", "promised_days", "promised_window",
                 "promised_window_sort"]].sort_values("order_id")


def build_fact_sales(order_details, fact_orders, dims) -> pd.DataFrame:
    """Grain: one row per order line (one product in one order)."""
    od = order_details.rename(columns={"OrderID": "order_id", "ProductID": "product_id",
                                       "UnitPrice": "unit_price", "Quantity": "quantity",
                                       "Discount": "discount"})
    fact = (od
            .merge(fact_orders[["order_id", "order_date_key", "customer_key", "employee_key",
                                "shipper_key"]], on="order_id", how="left")
            .merge(dims["dim_product"][["product_id", "product_key"]], on="product_id", how="left"))
    fact["gross_amount"] = (fact["unit_price"] * fact["quantity"]).round(2)
    fact["revenue"] = (fact["unit_price"] * fact["quantity"] * (1 - fact["discount"])).round(2)
    fact["discount_amount"] = (fact["gross_amount"] - fact["revenue"]).round(2)
    fact = fact.sort_values(["order_id", "product_id"]).reset_index(drop=True)
    fact.insert(0, "sales_line_id", fact.index + 1)
    return fact[["sales_line_id", "order_id", "order_date_key", "customer_key", "product_key",
                 "employee_key", "shipper_key", "quantity", "unit_price", "discount",
                 "gross_amount", "discount_amount", "revenue"]]


def transform(src: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    dims = {
        # dim_date runs one month past the scope so late shipments in January are covered
        "dim_date": build_dim_date(START_DATE, "2023-02-28"),
        "dim_customer": build_dim_customer(src["customers"]),
        "dim_product": build_dim_product(src["products"], src["categories"], src["suppliers"]),
        "dim_employee": build_dim_employee(src["employees"]),
        "dim_shipper": build_dim_shipper(src["shippers"]),
    }
    fact_orders = build_fact_orders(src["orders"], dims)
    fact_sales = build_fact_sales(src["order_details"], fact_orders, dims)
    return {**dims, "fact_orders": fact_orders, "fact_sales": fact_sales}


# --------------------------------------------------------------------------- load
SCHEMA_SQL = """
CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY, date TEXT NOT NULL, year INTEGER, quarter TEXT,
    month_number INTEGER, month_name TEXT, year_month TEXT, weekday TEXT, is_weekend INTEGER);
CREATE TABLE dim_customer (
    customer_key INTEGER PRIMARY KEY, customer_id TEXT NOT NULL UNIQUE, customer_name TEXT,
    city TEXT, country TEXT, region TEXT);
CREATE TABLE dim_product (
    product_key INTEGER PRIMARY KEY, product_id INTEGER NOT NULL UNIQUE, product_name TEXT,
    category TEXT, supplier TEXT, supplier_country TEXT, list_price REAL, discontinued INTEGER);
CREATE TABLE dim_employee (
    employee_key INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL UNIQUE, employee_name TEXT,
    title TEXT, manager TEXT, city TEXT, country TEXT);
CREATE TABLE dim_shipper (
    shipper_key INTEGER PRIMARY KEY, shipper_id INTEGER NOT NULL UNIQUE, shipper_name TEXT);
CREATE TABLE fact_orders (
    order_id INTEGER PRIMARY KEY,
    order_date_key    INTEGER NOT NULL REFERENCES dim_date(date_key),
    required_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    shipped_date_key  INTEGER REFERENCES dim_date(date_key),
    customer_key INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    employee_key INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    shipper_key  INTEGER NOT NULL REFERENCES dim_shipper(shipper_key),
    freight REAL, days_to_ship INTEGER, is_late INTEGER,
    promised_days INTEGER, promised_window TEXT, promised_window_sort INTEGER);
CREATE TABLE fact_sales (
    sales_line_id INTEGER PRIMARY KEY,
    order_id       INTEGER NOT NULL REFERENCES fact_orders(order_id),
    order_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    customer_key   INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    product_key    INTEGER NOT NULL REFERENCES dim_product(product_key),
    employee_key   INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    shipper_key    INTEGER NOT NULL REFERENCES dim_shipper(shipper_key),
    quantity INTEGER, unit_price REAL, discount REAL,
    gross_amount REAL, discount_amount REAL, revenue REAL);
CREATE INDEX ix_sales_date     ON fact_sales(order_date_key);
CREATE INDEX ix_sales_product  ON fact_sales(product_key);
CREATE INDEX ix_sales_customer ON fact_sales(customer_key);
"""


def load(tables: dict[str, pd.DataFrame]) -> None:
    WAREHOUSE_DB.parent.mkdir(parents=True, exist_ok=True)
    WAREHOUSE_DB.unlink(missing_ok=True)          # full reload: rebuild from scratch every run
    with sqlite3.connect(WAREHOUSE_DB) as dw:
        dw.executescript(SCHEMA_SQL)
        for name, df in tables.items():           # dimensions first, then facts
            df.to_sql(name, dw, if_exists="append", index=False)

    POWERBI_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        # utf-8-sig adds a BOM so Power BI and Excel read ü, é and – correctly
        df.to_csv(POWERBI_DIR / f"{name}.csv", index=False, encoding="utf-8-sig")


# --------------------------------------------------------------------------- reconcile
def reconcile(src_conn: sqlite3.Connection) -> None:
    """The warehouse must give exactly the same totals as the source system."""
    src = src_conn.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT o.OrderID),
               ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2)
        FROM Orders o JOIN [Order Details] od ON od.OrderID = o.OrderID
        WHERE o.OrderDate >= '{START_DATE}' AND o.OrderDate < '{END_DATE}'""").fetchone()
    with sqlite3.connect(WAREHOUSE_DB) as dw:
        tgt = dw.execute("""SELECT COUNT(*), COUNT(DISTINCT order_id), ROUND(SUM(revenue), 2)
                            FROM fact_sales""").fetchone()
    print(f"{'check':<14}{'source':>16}{'warehouse':>16}")
    ok = True
    for label, s, t in zip(["order lines", "orders", "revenue"], src, tgt):
        # revenue is rounded per line in the warehouse, so allow a few cents of difference
        match = abs(s - t) < 1.0
        ok &= match
        print(f"{label:<14}{s:>16,}{t:>16,}  {'OK' if match else 'MISMATCH'}")
    if not ok:
        raise SystemExit("Reconciliation failed: warehouse does not match the source.")


def main() -> None:
    with sqlite3.connect(SOURCE_DB) as src_conn:
        print(f"Extract   {SOURCE_DB.relative_to(ROOT)}  ({START_DATE} to {END_DATE}, end exclusive)")
        src = extract(src_conn)
        print("Transform building dimensions and facts")
        tables = transform(src)
        print(f"Load      {WAREHOUSE_DB.relative_to(ROOT)}  +  CSVs in {POWERBI_DIR.relative_to(ROOT)}")
        load(tables)
        for name, df in tables.items():
            print(f"          {name:<14}{len(df):>9,} rows")
        print("Reconcile")
        reconcile(src_conn)
    print("Done.")


if __name__ == "__main__":
    main()
