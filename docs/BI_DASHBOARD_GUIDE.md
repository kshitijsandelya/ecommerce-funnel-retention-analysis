# BI Dashboard Build Guide — Power BI (primary) and Tableau

**Why a BI tool as well as Streamlit?** Streamlit shows you can code a dashboard. Power BI / Tableau show you can work in the tools that most analyst job descriptions actually list. Doing both is a strong signal.

**Recommendation: build it in Power BI.** It is free (Power BI Desktop), appears in most Indian analyst job listings, and the DAX in `bi/measures.dax` is ready to paste.
> Power BI Desktop runs on **Windows only**. On Mac/Linux use Tableau Public (section 7), or Power BI Service in the browser (limited). I could not build the `.pbix` file for you here, so this guide gets you there in about 90 minutes. Only list Power BI on your resume once you have built and published it.

---

## 1. Get the data ready

Run the pipeline first (see SETUP_GUIDE.md). It creates:

| Folder | Use in BI |
|---|---|
| `exports/star_schema/` | the 8 star-schema tables (**import these for the data model**) |
| `exports/sql_results/` | pre-computed results of the 8 SQL queries (funnel, cohort matrix, RFM…) |

## 2. Import the tables (Power Query)

1. Open Power BI Desktop → **Home → Get data → Text/CSV**.
2. Load, from `exports/star_schema/`: `fact_orders.csv`, `dim_customers.csv`, `dim_date.csv`, `dim_products.csv`, `fact_order_items.csv`.
   (Optional: `dim_sellers`, `fact_payments`, `fact_reviews`.)
3. From `exports/sql_results/` load `02_cohort_retention.csv` (cohort matrix) and `06_rfm_segmentation.csv`.
4. For each table choose **Transform Data** and fix types (Power Query often guesses text for dates):

| Table | Column | Type |
|---|---|---|
| fact_orders | `purchase_date`, `order_month`, `cohort_month` | **Date** |
| fact_orders | `order_value`, `gmv`, `freight`, `net_revenue`, `leaked_value`, `at_risk_value` | Fixed decimal / Decimal |
| fact_orders | `is_late`, `is_delivered`, `f_*` | Whole / Decimal number |
| dim_date | `date` | **Date** |

5. **Close & Apply.**

> **Why import `fact_orders` only partly?** It has ~99k rows and 40 columns; that is tiny for Power BI. Don't be tempted to drop columns, you want the engineered features.

## 3. Build the data model (Model view)

Create these relationships (drag column to column). All are **many-to-one, single direction** — the "many" side is the fact table.

| From (many) | To (one) |
|---|---|
| `fact_orders[customer_id]` | `dim_customers[customer_id]` |
| `fact_orders[purchase_date]` | `dim_date[date]` |
| `fact_order_items[order_id]` | `fact_orders[order_id]` |
| `fact_order_items[product_id]` | `dim_products[product_id]` |

Then: select `dim_date` → **Table tools → Mark as date table** → choose `date`.

*Interview line:* "I modelled a star schema with `fact_orders` at the centre; filter context flows from the dimensions to the facts, so a state or date slicer filters everything consistently."

## 4. Create measures

Open `bi/measures.dax` and create each measure (**Table tools → New measure**). Create the `Funnel Stages` table (**Modeling → New table**) and the `Delay Bucket` calculated column as marked in that file.

Check your numbers against these, which come from the SQL layer (if they don't match, something is wrong with a relationship or data type):

| Measure | Expected (no filters) |
|---|---|
| Total Orders | 99,092 |
| GMV | ≈ R$ 15.94 M |
| Net Revenue | ≈ R$ 15.37 M |
| Leakage % | ≈ 3.57 % |
| Delivery Conversion % | ≈ 97.1 % |
| Late Delivery % | ≈ 8.1 % |
| Avg Review Score | ≈ 4.09 |
| Repeat Customer % | ≈ 3.1 % |

## 5. Design the 3 pages

Apply the theme first: **View → Themes → Browse for themes → `bi/olist_theme.json`**.
Set the canvas to 16:9. Put the same **slicers** (Date range, `customer_state`, `payment_type`) on every page — use **View → Sync slicers**.

### Page 1 — Executive Overview
| Visual | Fields |
|---|---|
| 5 × **Card** | GMV, Net Revenue, Delivery Conversion %, Repeat Customer %, Leakage % |
| **Combo chart** (column + line) | X: `dim_date[year_month]`; column: GMV; line: Total Orders |
| **Bar chart** | Y: `customer_state` (Top N = 10 by Net Revenue); X: Net Revenue |
| **Donut** | Legend: `payment_type`; Values: Total Orders |
| **Text box** | 2-line insight: Black Friday spike in Nov 2017; SP ≈ 37% of net revenue |

### Page 2 — Funnel & Retention
| Visual | Fields |
|---|---|
| **Funnel chart** | Category: `Funnel Stages[Stage]`; Values: `[Funnel Orders]` |
| **Matrix** (cohort heatmap) | Rows: `02_cohort_retention[cohort]`; Columns: `months_since_cohort`; Values: `retention_pct` (**Average**). Then **Format → Cell elements → Background color → Gradient** (white → blue). Filter out month 0 to make the colours meaningful. |
| **Card** | Repeat Customer % |
| **Text box** | "~97% of customers buy once; month-1 retention averages ~0.5%." |

> The cohort matrix uses the SQL result CSV (static, ignores slicers). That is a legitimate design choice: cohort retention is awkward in DAX, and pre-computing in SQL is how it's often done in practice. Say so in the interview.

### Page 3 — Leakage & Delivery
| Visual | Fields |
|---|---|
| **Waterfall chart** | Category: `leakage_bucket` (filter out "None (delivered)"); Y: Leaked Value |
| **Clustered column** | X: `Delay Bucket` (filter out "Not delivered"); Y: Avg Review Score |
| **Bar chart** | Y: `customer_state` (Top 10 by Late Delivery %, filter Total Orders ≥ 300); X: Late Delivery % |
| **Line chart** | X: `year_month`; Y: Leakage % |
| **Cards** | At-Risk Revenue, Late Delivery % |

### Finishing touches that make it look professional
- Titles that state the insight ("Orders 8+ days late average 1.7 stars"), not just the metric name.
- Same colour for the same meaning everywhere (blue = good/neutral, red = loss/late).
- Align visuals to a grid, consistent spacing, no 3D, no pie with > 4 slices.
- **View → Page view → Fit to page**, hide the field pane when screenshotting.

## 6. Publish / share

- **Home → Publish** to Power BI Service (needs a work/school account; a personal email is usually rejected).
- Without a work account: export **File → Export → PDF** and save screenshots to `docs/images/` for the README. Recruiters care about seeing it.
- Save `olist_dashboard.pbix` in the repo only if under ~100 MB (it will be well under).

---

## 7. Tableau (Tableau Public, free, works on Mac and Windows)

1. **Connect → Text file**, add `fact_orders.csv`; drag `dim_customers.csv` and `dim_date.csv` onto the canvas and relate them on `customer_id` and `purchase_date`/`date` (Tableau's *relationships* layer, not joins).
2. Create **calculated fields**:

| Name | Formula |
|---|---|
| GMV | `SUM([order_value])` |
| Net Revenue | `SUM([net_revenue])` |
| Leakage % | `SUM([leaked_value]) / SUM([order_value])` |
| Late Delivery % | `AVG([is_late])` |
| Delivery Conversion % | `SUM([is_delivered]) / COUNT([order_id])` |
| Customers | `COUNTD([customer_unique_id])` |
| Delay Bucket | `IF ISNULL([delivery_delay_days]) THEN "Not delivered" ELSEIF [delivery_delay_days] <= 0 THEN "1. On time" ELSEIF [delivery_delay_days] <= 3 THEN "2. 1-3 late" ELSEIF [delivery_delay_days] <= 7 THEN "3. 4-7 late" ELSE "4. 8+ late" END` |

3. Build the same 3 dashboards: KPI text tables + dual-axis monthly chart; funnel as a horizontal bar of the `f_*` sums (**Measure Names/Values**); cohort heatmap from `02_cohort_retention.csv` (Rows: cohort, Columns: months_since_cohort, **Marks → Square**, colour = retention_pct).
4. **File → Save to Tableau Public** gives you a live link for your resume.

## 8. Common problems

| Symptom | Cause / fix |
|---|---|
| Date axis shows text, not a hierarchy | Column imported as text → set type to **Date** in Power Query |
| GMV is ~double what you expect | A relationship was created many-to-many or both-directions; set to many-to-one, single direction |
| Slicers don't filter the cohort matrix | Expected — it's a pre-computed table not related to the model |
| `Late Delivery %` shows 100% or 0% | You used SUM / COUNTROWS instead of AVERAGE; `is_late` is blank for undelivered orders |
| Time-intelligence measures return blank | `dim_date` not marked as a Date table, or relationship is on the wrong column |
