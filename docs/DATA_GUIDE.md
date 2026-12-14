# Data Guide — understanding the Olist dataset

This guide explains the data the way you would explain it to an interviewer: what each table is, how tables join, and where the traps are.

**Source:** [Olist Brazilian E-Commerce Public Dataset (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) — about 100k real orders placed on Brazilian marketplaces between 2016 and 2018, anonymised by Olist. Currency is Brazilian Real (R$).

## 1. The raw tables (what you download)

| File | One row = | Key columns |
|---|---|---|
| `olist_orders_dataset` | one order | `order_id`, `customer_id`, `order_status`, purchase / approved / carrier / delivered / estimated-delivery timestamps |
| `olist_order_items_dataset` | one item in an order | `order_id`, `order_item_id`, `product_id`, `seller_id`, `price`, `freight_value` |
| `olist_order_payments_dataset` | one payment on an order | `order_id`, `payment_type`, `payment_installments`, `payment_value` |
| `olist_order_reviews_dataset` | one review | `review_id`, `order_id`, `review_score` (1-5) |
| `olist_customers_dataset` | one **order's** customer record | `customer_id`, `customer_unique_id`, `customer_state` |
| `olist_products_dataset` | one product | `product_id`, `product_category_name` (Portuguese) |
| `olist_sellers_dataset` | one seller | `seller_id`, `seller_state` |
| `product_category_name_translation` | one category | Portuguese → English name |

(The geolocation file is not used.)

## 2. How the tables join

```
customers ──(customer_id)──► orders ◄──(order_id)── order_items ──(product_id)──► products ──► category translation
                               ▲   ▲                      └──(seller_id)──► sellers
                  (order_id)   │   │ (order_id)
                          payments  reviews
```

An order has **one customer**, **many items**, **one or more payments**, and **zero or one reviews** (in theory — see traps).

## 3. The traps (and what the ETL does about each)

| # | Trap | Why it matters | Fix in `etl_pipeline.py` |
|---|---|---|---|
| 1 | **`customer_id` is NOT a person.** Olist generates a new `customer_id` for every order. The real person is `customer_unique_id` (99,441 `customer_id`s but only 96,096 people). | Using `customer_id` makes every customer look like a one-time buyer, so retention shows ~0%. | All retention / repeat / RFM logic uses `customer_unique_id`. |
| 2 | **Duplicate reviews.** 551 orders have more than one review. | Joining reviews to orders duplicates order rows and inflates revenue. | Keep the latest review per order. |
| 3 | **Impossible timestamps.** 166 orders have a carrier or delivery date *before* the purchase date. | Gives negative delivery times. | Set those timestamps to NULL and log it. |
| 4 | **Delivered orders with no delivery date** (8 rows). | Cannot calculate lateness. | Kept, but excluded from delay metrics. |
| 5 | **Orders with no items** (~775), mostly canceled / unavailable. | Their revenue would be 0 and leakage understated. | `order_value` falls back to the payment amount (`value_source` column says which was used). |
| 6 | **`not_defined` payment type** (3 rows) and zero-value payments. | Noise in payment analysis. | Drop the 3 undefined rows; keep zero-value voucher adjustments. |
| 7 | **Category names in Portuguese**, 623 products with no/unknown translation. | Unreadable charts. | Join the translation table; fall back to Portuguese or `unknown`. |
| 8 | **Sparse months.** 2016 has a few hundred orders; Sep/Oct 2018 only a handful. | Distorts monthly trends. | Analyse only **Jan 2017 – Aug 2018** (cohort and sequence fields are computed on full history *before* trimming). |
| 9 | **Right-censoring.** Customers who first bought recently haven't had time to return. | Makes recent cohorts look worse than they are. | Cohort cells after Aug 2018 are hidden; repeat-rate tests use only first orders with a full 180-day follow-up. |

## 4. The cleaned star schema (what you query)

| Table | Type | Grain |
|---|---|---|
| `fact_orders` | fact | one row per order — **the main analysis table** (≈99k rows, 40 columns incl. engineered features) |
| `fact_order_items` | fact | one row per item |
| `fact_payments` | fact | one row per payment |
| `fact_reviews` | fact | one row per order (deduplicated) |
| `dim_customers` | dimension | one row per `customer_id` (with `customer_unique_id`, state, city) |
| `dim_products` | dimension | one row per product (with English category) |
| `dim_sellers` | dimension | one row per seller |
| `dim_date` | dimension | one row per calendar day |

### Engineered features in `fact_orders`

| Column | Meaning |
|---|---|
| `order_seq` | 1 for a customer's first order, 2 for their second… |
| `cohort_month` | month of the customer's first-ever order |
| `months_since_cohort` | months between the cohort month and this order's month |
| `repeat_180d` | 1 if the customer ordered again within 180 days of this order |
| `delivery_days` | purchase → delivered, in days |
| `delivery_delay_days` | delivered − estimated date; **> 0 means late** |
| `is_late` | 1 if late, 0 if on time/early, blank if not delivered |
| `order_value` | items + freight (or payment amount fallback) |
| `net_revenue` | `order_value` if delivered, else 0 |
| `basket_size` | number of items |
| `leakage_bucket`, `leaked_value` | see METRICS_GLOSSARY.md |
| `at_risk_value` | `order_value` of orders delivered late that got a 1-2★ review |
| `f_placed` … `f_reviewed` | 0/1 flags for each funnel stage |

## 5. Questions to ask of any new dataset (a reusable habit)

1. What is one row? (grain) 2. What is the real entity ID? 3. What are the date columns and their range? 4. Where are nulls and duplicates? 5. Do totals reconcile across tables? 6. Which months are incomplete?
