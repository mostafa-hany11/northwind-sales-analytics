# Interview preparation – Northwind Sales Analytics

Short, honest answers in simple English. Learn the **idea**, not the exact words.

## A. The project

**1. Tell me about your project.**
I built an end-to-end business-intelligence solution for a food trading company. A Python ETL pipeline loads three years of sales data, about 163,000 order lines, from the operational database into a star-schema data warehouse. I check the data with 28 data-quality rules, answer 17 business questions with SQL, and show the results in a dashboard. It ends with a management report with recommendations.

**2. What was your most important finding?**
23 % of orders were delivered late. The obvious idea is to blame the shipping companies, but all three were almost the same, around 23 %. When I grouped the orders by the delivery time the company had promised, the late rate went from 65 % for orders promised within a week to 0 % for orders promised four weeks ahead, while shipping always took about 8 days. Orders promised in under 14 days were 43 % of the orders but caused 89 % of the late deliveries. So the problem is in the order process: the company promises dates it cannot meet.

**3. What would you recommend to management?**
First, stop promising delivery in less than 14 days, or offer a paid express option that gets priority. Orders promised 14 days or more are late only 4.5 % of the time today. Second, check the product master data: eight products marked as discontinued still bring 17 % of revenue. Third, reduce the dependency on the top products; one wine alone brings 12 % of revenue.

**4. Why is this an Information Systems project and not only data analysis?**
Because it connects the technical side, database design, ETL and data quality, with the business side, KPIs, processes and decisions. The main finding is about a business process, and two findings are about master data and data governance. That is exactly the link between business and IT.

**5. What was the hardest part?**
Defining things correctly. For example, "late" sounds simple, but the dates have a time of day. If you compare timestamps, 24.5 % of orders are late; if you compare calendar days, 23.0 %. I chose calendar days because that is what the customer experiences, and I wrote the rule down so every report uses the same definition.

**6. What would you do with more time or real data?**
Add cost data to analyse profit instead of revenue, load the data incrementally instead of a full reload, schedule the pipeline to run every night, and test the express-delivery idea with a pilot before changing the process for all customers.

**7. What are the limits of your analysis?**
The data is the Northwind sample database, partly generated, so patterns are more even than in a real company. There are no costs, so I analyse revenue, not profit. And no discounts were given in 2020–2022, so I could not study discounts.

## B. Data modelling and data warehousing

**8. What is the difference between OLTP and OLAP?**
OLTP is the operational system: it records transactions, like a new order, and is normalised so there is no duplicated data. OLAP is for analysis: it reads and aggregates large amounts of data, so it uses a simpler model like a star schema. You separate them so reports do not slow down daily operations.

**9. What is a star schema?**
A fact table in the middle with the numbers, like revenue and quantity, and dimension tables around it with the descriptions you filter by, like customer, product and date. It is easy to understand and fast to query.

**10. What is the grain of a fact table? What grain did you choose?**
The grain is what one row means. I have two fact tables: `fact_sales`, one row per order line, for revenue and quantity, and `fact_orders`, one row per order, for freight and delivery. Freight belongs to the whole order; if I stored it on every line, an order with 40 products would count its freight 40 times.

**11. What is a surrogate key and why use it?**
A key created by the warehouse, usually 1, 2, 3…, instead of the ID from the source system. Source IDs can change or contain errors; in this data one customer ID even had a trailing space. With surrogate keys the warehouse stays independent of the source.

**12. What is a conformed dimension?**
A dimension shared by several fact tables, like `dim_customer` and `dim_date`, which both facts use. That lets you compare revenue and delivery performance by the same customer or month.

**13. Why didn't you connect the two fact tables directly in Power BI?**
That would create two filter paths between the same tables, which is ambiguous. They are connected through the shared dimensions instead. The trade-off is that the category filter does not affect delivery figures, which is correct, because one order contains products from many categories.

**14. What is ETL?**
Extract the data from the source, Transform it (clean it, apply business rules, build keys) and Load it into the warehouse. Mine is a Python script that does a full reload in about six seconds.

**15. How do you know the warehouse is correct?**
The pipeline ends with a reconciliation: the number of order lines and orders and the total revenue in the warehouse must equal the source, to the cent. If they do not match, the pipeline stops.

## C. Data quality

**16. What data-quality checks did you do?**
28 checks in five groups: completeness (missing values), uniqueness (duplicates), validity (no negative quantities or prices), consistency (no order shipped before it was placed) and referential integrity (every order points to a real customer, product and shipper). Each check counts problem rows, so zero means pass.

**17. Did you find any problems?**
Yes, three. Two customers named "IT" with no address look like test records in the live system, but they have 83 real orders, so I kept them as country "Unknown" and flagged them for the data owner. Eight discontinued products are still selling. And the definition of "late" needed a decision. I found the duplicate names when my dashboard showed 92 customers instead of 93: two customers had the same name, so I changed it to count by key.

## D. SQL

**18. What is a JOIN?**
It combines rows from two tables that share a key, for example orders and order lines through the order ID. An inner join keeps only matching rows; a left join keeps all rows from the left table.

**19. Why COUNT(DISTINCT order_id)?**
Because one order has many lines. Without DISTINCT the same order would be counted once per product.

**20. What is a CTE?**
A named temporary result defined with `WITH … AS (…)` at the start of a query. It makes long queries readable, like steps.

**21. What is a window function? Give an example.**
It calculates a value for each row while looking at other rows, without merging rows like GROUP BY. I used `LAG()` to get last year's revenue and calculate growth, `NTILE(4)` to give customers RFM scores from 1 to 4, and a running `SUM() OVER (ORDER BY …)` for the Pareto analysis.

**22. Difference between WHERE and HAVING?**
WHERE filters rows before grouping; HAVING filters groups after GROUP BY, for example "countries with more than 100 orders".

## E. Business analysis and BI

**23. What is Pareto or ABC analysis? What did you find?**
It ranks items by their share of revenue. Here 16 of 77 products bring half the revenue, and one product alone brings 12 %. That shows where supply must be secure and which slow products could be removed.

**24. What is RFM?**
A way to segment customers by Recency (how recently they bought), Frequency (how often) and Monetary value (how much). It helps sales decide whom to reward and whom to re-activate.

**25. Measure vs. calculated column in Power BI?**
A calculated column is computed once per row and stored. A measure is computed on the fly for whatever filters the user selects, for example total revenue for 2021 and Beverages.

**26. What does SAMEPERIODLASTYEAR do?**
It shifts the current date filter back one year, so I can compare revenue with the previous year. It needs a proper date table, which is why `dim_date` is marked as the date table.

## F. Motivation

**27. Why do you want to study International Information Systems?**
In this project I saw that the most valuable insights were not technical: they were about a business process and about the quality of master data. I want to understand both sides more deeply, how information systems are designed and how they support business processes in international companies, and IIS combines exactly that.

**28. What did you learn from the project?**
That the first answer is often wrong: the data first pointed at the shippers. And that numbers depend on definitions, so a good information system needs clear, documented rules and checks before anyone builds a dashboard.
