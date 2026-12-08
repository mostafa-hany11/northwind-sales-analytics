-- Northwind Sales Analytics: business questions (SQLite)
-- Period analysed: 2020-01-01 to 2022-12-31
-- Revenue = UnitPrice * Quantity * (1 - Discount)

-- Q1 – Headline KPIs
-- How many orders and customers did the company have in 2020–2022, how much revenue, and what is the average order value?
SELECT COUNT(DISTINCT o.OrderID)                                   AS orders,
       COUNT(DISTINCT o.CustomerID)                                AS customers,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount))
             / COUNT(DISTINCT o.OrderID), 2)                        AS avg_order_value
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01';

-- Q2 – Revenue trend by month
-- Is revenue growing, shrinking or seasonal?
SELECT strftime('%Y-%m', o.OrderDate)                              AS month,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY month
ORDER BY month;

-- Q3 – Top 10 products by revenue
-- Which products bring in the most money?
SELECT p.ProductName                                               AS product,
       SUM(od.Quantity)                                            AS units,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
JOIN Products p         ON p.ProductID = od.ProductID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY p.ProductName
ORDER BY revenue DESC
LIMIT 10;

-- Q4 – Revenue by category
-- Which product categories matter most?
SELECT c.CategoryName                                              AS category,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
JOIN Products p         ON p.ProductID = od.ProductID
JOIN Categories c       ON c.CategoryID = p.CategoryID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY c.CategoryName
ORDER BY revenue DESC;

-- Q5 – Top 10 countries
-- Where are the most valuable markets?
SELECT COALESCE(cu.Country, 'Unknown')                             AS country,
       COUNT(DISTINCT o.OrderID)                                   AS orders,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
JOIN Customers cu       ON cu.CustomerID = o.CustomerID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY country
ORDER BY revenue DESC
LIMIT 10;

-- Q6 – Top 10 customers
-- Which customers are the most important?
SELECT cu.CompanyName                                              AS customer,
       COALESCE(cu.Country, 'Unknown')                             AS country,
       COUNT(DISTINCT o.OrderID)                                   AS orders,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
JOIN Customers cu       ON cu.CustomerID = o.CustomerID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY cu.CustomerID
ORDER BY revenue DESC
LIMIT 10;

-- Q7 – Sales performance by employee
-- How do the sales employees compare?
SELECT e.FirstName || ' ' || e.LastName                            AS employee,
       COUNT(DISTINCT o.OrderID)                                   AS orders,
       ROUND(SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)), 2) AS revenue
FROM Orders o
JOIN [Order Details] od ON od.OrderID = o.OrderID
JOIN Employees e        ON e.EmployeeID = o.EmployeeID
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
GROUP BY e.EmployeeID
ORDER BY revenue DESC;

-- Q8 – Late shipments by shipper
-- Which shipping company delivers late most often? (late = shipped on a later calendar day than the required date)
SELECT s.CompanyName                                               AS shipper,
       COUNT(*)                                                    AS shipped_orders,
       SUM(CASE WHEN date(o.ShippedDate) > date(o.RequiredDate) THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100.0 * SUM(CASE WHEN date(o.ShippedDate) > date(o.RequiredDate) THEN 1 ELSE 0 END)
             / COUNT(*), 1)                                        AS late_pct
FROM Orders o
JOIN Shippers s ON s.ShipperID = o.ShipVia
WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
  AND o.ShippedDate IS NOT NULL
GROUP BY s.CompanyName
ORDER BY late_pct DESC;

-- Q9 – Year-over-year growth by category (window function)
-- How did each category grow from year to year? Uses a CTE and the LAG() window function.
WITH yearly AS (
    SELECT c.CategoryName                                              AS category,
           strftime('%Y', o.OrderDate)                                 AS year,
           SUM(od.UnitPrice * od.Quantity * (1 - od.Discount))         AS revenue
    FROM Orders o
    JOIN [Order Details] od ON od.OrderID = o.OrderID
    JOIN Products p         ON p.ProductID = od.ProductID
    JOIN Categories c       ON c.CategoryID = p.CategoryID
    WHERE o.OrderDate >= '2020-01-01' AND o.OrderDate < '2023-01-01'
    GROUP BY category, year
)
SELECT category,
       year,
       ROUND(revenue, 2)                                               AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (PARTITION BY category ORDER BY year))
             / LAG(revenue) OVER (PARTITION BY category ORDER BY year), 1) AS growth_pct
FROM yearly
ORDER BY category, year;
