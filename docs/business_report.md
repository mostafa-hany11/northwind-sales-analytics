# Northwind Traders – Sales & Delivery Review 2020–2022

*Management summary · prepared from the Northwind data warehouse*

## In one paragraph
Northwind made **120.0 M** in revenue in 2020–2022: 4,148 orders from 93 customers in 21 countries. Revenue is stable (+6.4 % in 2021, −3.9 % in 2022). The decline in 2022 comes from **fewer orders, not lower prices**. The customer base is healthy and not concentrated, but the product range depends heavily on a few products. The biggest operational problem is delivery: **23 % of orders ship late**, and the analysis shows that the cause is **the delivery dates the company promises**, not the shipping companies.

## Key figures

| | 2020 | 2021 | 2022 | Total |
|---|---:|---:|---:|---:|
| Revenue | 38.9 M | 41.4 M | 39.7 M | **120.0 M** |
| Change vs. previous year | – | +6.4 % | −3.9 % | |
| Orders | 1,376 | 1,420 | 1,352 | **4,148** |
| Average order value | 28.2 k | 29.1 k | 29.4 k | **28.9 k** |
| Orders shipped late | 23.3 % | 22.3 % | 23.4 % | **23.0 %** |

*Currency is not stated in the source data; amounts are shown as given.*

## Findings

**1. Late deliveries are caused by unrealistic promise dates.**
All three shippers perform almost the same (22.7–23.5 % late, 7.6–8.1 days to ship). The difference is in what the company promises: orders promised within 0–6 days are late **65 %** of the time, orders promised 28 or more days ahead **0 %**. Shipping takes about 7.8 days no matter what was promised. Orders promised in under 14 days are 43 % of all orders but cause **89 % of the late deliveries**.

**2. Eight "discontinued" products bring 17 % of revenue.**
Products flagged as discontinued in the product master data sold until the last days of 2022 and include the #2 and #3 best sellers. Either the master data is wrong, or the company is about to lose a sixth of its revenue.

**3. The product range is concentrated; the customer base is not.**
16 of 77 products (A class) bring 50.6 % of revenue. One wine, Côte de Blaye, brings 12.1 % on its own and 58 % of the Beverages category. In contrast, the top 10 customers bring only 13.9 % of revenue: losing one customer is not a big risk.

**4. Three markets bring 38 % of revenue.** USA, France and Germany together bring 37.6 %.

**5. Clear seasonal pattern.** July, August and December are about 9 % above an average month; April is about 15 % below.

**6. Data quality is good, with two issues for the data owner.** 28 automated checks found no broken keys or invalid values. Two customer records (`Val2 `, `VALON`, both named "IT", no address) look like test data in the live system, and the discontinued flag (finding 2) needs to be checked.

## Recommendations

| Priority | Action | Owner | Expected effect |
|---|---|---|---|
| 1 | At order entry, do not promise delivery in under 14 days, or offer a paid **express** option handled first | Sales / order management | Late rate from 23 % towards ~5 % (the late rate of orders promised 14+ days today is 4.5 %), without changing shippers |
| 2 | Review the `Discontinued` flag of the 8 products with Purchasing; fix the master data or plan replacements | Product management / IT | Reliable reports; no surprise loss of 17 % of revenue |
| 3 | Secure supply and prices of the 16 A-class products, especially Côte de Blaye; review the 35 C-class products | Purchasing | Lower dependency on one product; simpler range |
| 4 | Contact *Loyal – check in* and *Needs attention* customers (RFM segments) to win back order volume | Sales | Reverse the −4 % in orders |
| 5 | Plan stock and staff for the July–August and December peaks | Operations | Fewer stock-outs and delays at peak times |
| 6 | Remove or correct the two test customer records; add input validation for customer IDs | IT | Clean master data |

## Method and limits
Data from the operational database was loaded into a star-schema warehouse with a Python ETL pipeline, checked with 28 data-quality rules and reconciled with the source (same row count and revenue to the cent). The analysis used SQL (joins, CTEs, window functions) and is shown in a Power BI / HTML dashboard.
Limits: the data is the extended **Northwind sample database** (partly generated, so patterns are more even than in a real company); it contains no costs, so the review covers revenue, not profit; no discounts were given in 2020–2022.
