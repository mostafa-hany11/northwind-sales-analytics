<div dir="rtl">

# دليل بناء الـ Dashboard في Power BI (حوالي ساعة)

> **اختياري.** المشروع كامل من غير الخطوة دي: الـ Dashboard التفاعلي موجود في `dashboard/index.html`. الدليل ده لو حبيت تعمل نفس الـ Dashboard في Power BI بعدين.

الداتا جاهزة في فولدر `powerbi/data`. دي **7 جداول** على شكل **Star schema** (جداول حقائق في النص، وحواليها جداول الأوصاف). المطلوب منك تربطهم ببعض وتبني نفس الـ Dashboard اللي في `images/dashboard.png`.

> لو الفولدر `powerbi/data` مش موجود، شغّل الأول: `python etl/extract_transform_load.py`

---

## الخطوة 0: الإعدادات (دقيقتين، مهمة جدًا)
لو إعدادات اللابتوب ألماني أو عربي، Power BI ممكن يقرا `112.5` على إنها `1125`.

**File ← Options and settings ← Options ← CURRENT FILE ← Regional Settings ← Locale for import = English (United States)** ← OK

---

## الخطوة 1: استيراد الـ 7 جداول (10 دقايق)
1. **Home ← Get data ← Text/CSV** ← اختار `powerbi/data/fact_sales.csv` ← **Transform Data**.
2. في Power Query: **Home ← New Source ← Text/CSV** وهات باقي الملفات واحد واحد:
   `fact_orders`، `dim_date`، `dim_customer`، `dim_product`، `dim_employee`، `dim_shipper`.
3. اتأكد من نوع الأعمدة (الأيقونة اللي على شمال اسم العمود):

| الجدول | العمود | النوع |
|---|---|---|
| dim_date | `date` | **Date** |
| كل الجداول | أي عمود آخره `_key` أو `_id` | **Whole Number** (ما عدا `customer_id` بيبقى Text) |
| fact_sales | `unit_price`، `discount`، `gross_amount`، `discount_amount`، `revenue` | **Decimal Number** |
| fact_orders | `freight` | **Decimal Number** |
| fact_orders | `is_late`، `days_to_ship`، `promised_days`، `promised_window_sort` | **Whole Number** |

4. **Close & Apply**.

---

## الخطوة 2: العلاقات (Model view) (10 دقايق)
دوس على أيقونة **Model view** على الشمال (شكل 3 مربعات متوصلين). اسحب العمود من جدول الحقائق لنفس العمود في جدول الأوصاف:

| من (Many) | إلى (One) |
|---|---|
| `fact_sales[order_date_key]` | `dim_date[date_key]` |
| `fact_sales[customer_key]` | `dim_customer[customer_key]` |
| `fact_sales[product_key]` | `dim_product[product_key]` |
| `fact_sales[employee_key]` | `dim_employee[employee_key]` |
| `fact_sales[shipper_key]` | `dim_shipper[shipper_key]` |
| `fact_orders[order_date_key]` | `dim_date[date_key]` |
| `fact_orders[customer_key]` | `dim_customer[customer_key]` |
| `fact_orders[employee_key]` | `dim_employee[employee_key]` |
| `fact_orders[shipper_key]` | `dim_shipper[shipper_key]` |

- كل علاقة لازم تبقى **Many-to-one (*:1)** و **Single** direction.
- **ماتربطش** `fact_sales` بـ `fact_orders` ببعض مباشرة. الاتنين بيتقابلوا عن طريق الـ dimensions المشتركة (اسمها **conformed dimensions**). لو ربطتهم هيبقى فيه أكتر من طريق بين نفس الجداول (ambiguity) وPower BI هيعطّل علاقة.
- Power BI ممكن يعمل علاقات لوحده غلط. امسح أي علاقة مش في الجدول اللي فوق.

**Mark as date table:** كليك يمين على `dim_date` ← **Mark as date table** ← اختار عمود `date`. ده لازم عشان `SAMEPERIODLASTYEAR` تشتغل.

**ترتيب الشهور:** اختار عمود `dim_date[month_name]` ← **Column tools ← Sort by column ← month_number**. وكمان `fact_orders[promised_window]` ← **Sort by column ← promised_window_sort**.

---

## الخطوة 3: الـ Measures (10 دقايق)
كليك يمين على `fact_sales` ← **New measure** ← انسخ measure واحدة من `powerbi/dax_measures.txt` ← Enter. كرر لكل الـ measures.

التنسيق (اختار الـ measure ← **Measure tools**):
- `Late Orders %` و `Revenue YoY %` و `Revenue Share %` ← **Percentage**، رقم عشري واحد.
- `Total Revenue` و `Avg Order Value` ← **Whole number** مع الفواصل (أو Currency).

---

## الخطوة 4: بناء الصفحة (30 دقيقة)

```
┌──────────────────────────────────────────────────────────────────┐
│ Northwind Sales Dashboard 2020–2022          [Year ▾] [Category ▾]│
├──────────┬──────────┬───────────┬───────────────┬────────────────┤
│ Revenue  │ Orders   │ Customers │ Avg Order Val │ Late Orders %  │
├──────────┴──────────┴─────┬─────┴───────────────┴────────────────┤
│ Revenue by month (line)   │ Revenue by category (bar)            │
├───────────────────────────┼──────────────────────────────────────┤
│ Top 10 products (bar)     │ Top 10 countries (bar)               │
├───────────────────────────┼──────────────────────────────────────┤
│ Late % by promised window │ Late % by shipper                    │
└───────────────────────────┴──────────────────────────────────────┘
```

| الـ Visual | النوع | الإعداد |
|---|---|---|
| العنوان | Text box | `Northwind Sales Dashboard 2020–2022`، حجم 20، Bold |
| 5 كروت | **Card** (أو Card (new)) | واحد لكل measure: `Total Revenue`، `Orders`، `Customers`، `Avg Order Value`، `Late Orders %` |
| الإيراد بالشهر | **Line chart** | X: `dim_date[year_month]`، Y: `Total Revenue` |
| الإيراد بالفئة | **Clustered bar chart** | Y: `dim_product[category]`، X: `Total Revenue`، (…) ← Sort descending |
| أعلى 10 منتجات | **Clustered bar chart** | Y: `dim_product[product_name]`، X: `Total Revenue`. في الـ **Filters pane**: product_name ← **Top N** ← 10 ← By value: `Total Revenue` ← Apply |
| أعلى 10 دول | **Clustered bar chart** | Y: `dim_customer[country]`، X: `Total Revenue`، Top N = 10 زي اللي فوق |
| التأخير حسب المدة الموعودة | **Clustered column chart** | X: `fact_orders[promised_window]`، Y: `Late Orders %` |
| التأخير حسب شركة الشحن | **Clustered column chart** | X: `dim_shipper[shipper_name]`، Y: `Late Orders %` |
| فلتر السنة | **Slicer** | `dim_date[year]`، Style: Tile أو Dropdown |
| فلتر الفئة | **Slicer** | `dim_product[category]`، Dropdown |

**ملحوظة ذكية تقولها لو سألوك:** فلتر الـ Category مش بيأثر على كروت وcharts التأخير، لأن `fact_orders` مستواها **طلب كامل** (الطلب الواحد فيه منتجات من فئات كتير)، فمفيش علاقة بينها وبين `dim_product`. ده قرار تصميم مقصود، مش غلط.

**اللمسات الأخيرة:**
- **View ← Themes** ← ثيم هادي.
- **Format ← General ← Title** لكل chart: عنوان واضح.
- Data labels: شغّلها في الـ bar charts.

---

## الخطوة 5: اختبر وتأكد
اختار سنة 2022 من الـ Slicer. الأرقام لازم تبقى:

| الكارت | كل السنين | 2022 |
|---|---|---|
| Total Revenue | 119,960,053 | 39,742,066 |
| Orders | 4,148 | 1,352 |
| Customers | 93 | 93 |
| Late Orders % | 23.0 % | 23.4 % |

لو الأرقام مختلفة، غالبًا علاقة ناقصة أو نوع عمود غلط (راجع الخطوة 1 و2).

---

## الخطوة 6: الحفظ
1. **File ← Save as** ← `powerbi/Northwind_Sales_Dashboard.pbix`
2. خد Screenshot (`Win + Shift + S`) واحفظه `images/powerbi_dashboard.png`.

</div>
