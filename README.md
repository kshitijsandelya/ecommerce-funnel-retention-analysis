# E-Commerce Funnel, Retention & Revenue Leakage Analysis

An end-to-end analysis of the Olist Brazilian E-Commerce dataset to understand order performance, customer retention, delivery issues and revenue leakage.

The project uses Python for data cleaning and analysis, SQL for business queries, statistical tests to investigate customer behaviour, and Streamlit to present the findings through an interactive dashboard.

**[🚀 Live Interactive Dashboard](https://ecommerce-funnel-retention-analysis.streamlit.app/)**

## Dashboard Preview

### 1. Overview

![E-Commerce Overview](docs/images/dashboard_overview.png)

### 2. Order Funnel & Customer Retention

![Funnel and Retention](docs/images/dashboard_funnel_retention.png)

### 3. Revenue Leakage & Delivery Impact

![Revenue Leakage](docs/images/dashboard_leakage_delivery.png)

## Project Overview

The analysis is based on the public [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), covering orders placed between January 2017 and August 2018.

The main objective was to explore three business questions:

- Where do orders get delayed or lost between placement and delivery?
- How frequently do customers return to make another purchase?
- How does delivery performance relate to customer satisfaction and repeat purchases?

The project covers data preparation, exploratory analysis, SQL-based reporting, statistical testing and dashboard development.

## Key Findings

| Metric                        |    Result |
| ----------------------------- | --------: |
| Total orders                  |    99,092 |
| Unique customers              |    95,774 |
| Gross merchandise value (GMV) | R$ 15.94M |
| Net revenue                   | R$ 15.37M |
| Order-to-delivery conversion  |     97.1% |
| Revenue leakage               |     3.57% |
| Repeat customer rate          |      3.1% |
| At-risk revenue               |   R$ 745K |

Some observations from the analysis:

- **Order fulfilment:** Approximately 97.1% of placed orders reached the delivered stage. The largest stage-level drop-off occurred between approval and shipment.
- **Revenue leakage:** Around R$569K in order value was associated with cancelled, unavailable and stuck-in-pipeline orders.
- **Customer retention:** Only around 3.1% of customers made repeat purchases, highlighting a potential customer retention problem.
- **Delivery and satisfaction:** Late deliveries received considerably lower reviews than on-time deliveries (approximately 2.57 versus 4.30 stars).
- **Repeat purchases and delivery:** Customers with late first deliveries had a lower observed 180-day repeat rate (2.73% versus 3.22%). However, the difference was not statistically significant (p = 0.083).
- **Payment methods:** Voucher orders had a higher observed failure rate, although the overall association between payment type and order failure was weak.

These findings are based on the project's current analytical outputs. The statistical results indicate associations, not proof of causation.

## Tech Stack

| Area                 | Technologies                  |
| -------------------- | ----------------------------- |
| Programming          | Python                        |
| Data manipulation    | Pandas, NumPy                 |
| Database             | SQLite                        |
| Querying             | SQL                           |
| Statistical analysis | SciPy, Statsmodels            |
| Visualization        | Plotly                        |
| Dashboard            | Streamlit                     |
| Testing              | Pytest                        |
| Development tools    | Jupyter Notebook, Git, GitHub |

## Project Workflow

The project follows this workflow:

1. **Data preparation:** Load the original Olist CSV files and clean inconsistent records, duplicates and timestamps.
2. **ETL pipeline:** Transform the data, engineer analytical features and create a SQLite database.
3. **Data validation:** Run automated tests to check the quality and consistency of the transformed data.
4. **SQL analysis:** Execute eight queries covering order funnel conversion, cohort retention, revenue leakage, monthly KPIs, delivery performance, RFM segmentation and regional performance.
5. **Statistical analysis:** Use three hypothesis tests to investigate the relationship between delivery delays, customer reviews, repeat purchases and payment methods.
6. **Dashboard:** Present the results through an interactive Streamlit application with date, state and payment filters.

## SQL Analysis

The project includes eight analytical SQL queries:

| Query | Analysis                        |
| ----- | ------------------------------- |
| 01    | Order funnel conversion         |
| 02    | Cohort retention                |
| 03    | Revenue leakage waterfall       |
| 04    | Monthly KPIs and revenue trends |
| 05    | Delivery delay impact           |
| 06    | RFM customer segmentation       |
| 07    | Product category performance    |
| 08    | State-wise delivery performance |

SQL concepts used include CTEs, joins, aggregations, `UNION ALL`, window functions, `LAG`, `FIRST_VALUE`, `RANK` and running totals.

## Statistical Analysis

Three statistical tests were performed:

- **Mann-Whitney U test:** Compared review scores for late and on-time deliveries.
- **Two-proportion z-test:** Examined whether late first deliveries were associated with lower 180-day repeat purchase rates.
- **Chi-square test:** Investigated the association between payment method and order failure.

Effect sizes and confidence intervals were also considered to avoid relying on p-values alone.

## Repository Structure

```text
ecommerce-funnel-retention-analysis/
│
├── app/                  # Streamlit dashboard
├── bi/                   # DAX measures and BI theme
├── data/                 # Raw and processed data (not tracked)
├── docs/
│   ├── images/           # Dashboard screenshots
│   ├── DATA_GUIDE.md
│   ├── METRICS_GLOSSARY.md
│   └── BI_DASHBOARD_GUIDE.md
│
├── exports/
│   ├── dashboard_orders.csv.gz
│   ├── sql_results/
│   └── stats_results.json
│
├── notebooks/            # Exploratory analysis
├── sql/                  # Eight SQL queries
├── src/                  # ETL and analysis scripts
├── tests/                # Data quality tests
│
├── .gitignore
└── requirements.txt
```

## Running the Project Locally

### Prerequisites

- Python 3.12 recommended
- Git

### 1. Clone the repository

```bash
git clone https://github.com/kshitijsandelya/ecommerce-funnel-retention-analysis.git

cd ecommerce-funnel-retention-analysis
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv

.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Prepare the dataset

Download the Olist dataset from Kaggle:

https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Place the required CSV files inside:

```text
data/raw/
```

Refer to `docs/DATA_GUIDE.md` for information about the dataset.

### 5. Run the ETL pipeline

```bash
python src/etl_pipeline.py
```

This creates the SQLite database and the processed dashboard dataset.

### 6. Run the data quality tests

```bash
python -m pytest -q
```

### 7. Execute the SQL analyses

```bash
python src/run_sql.py
```

The query results are saved in `exports/sql_results/`.

### 8. Run statistical analysis

```bash
python src/stats_analysis.py
```

### 9. Launch the dashboard

```bash
python -m streamlit run app/streamlit_app.py
```

Open `http://localhost:8501` in your browser.

## Limitations

- The dataset covers 2017–2018, so the findings may not represent current marketplace behaviour.
- Browsing and shopping-cart activity is unavailable; consequently, the funnel starts at order placement.
- Statistical associations do not establish causation.
- Repeat purchases are relatively uncommon, limiting the statistical power of the repeat-purchase analysis.
- Orders classified as stuck in the pipeline depend on the available dataset snapshot.

## Data Source

Olist Brazilian E-Commerce Public Dataset:

https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

The original dataset is not included in this repository. Users should obtain it from Kaggle.

## Author

**Kshitij Sandelya**

B.Tech, Electronics and Communication Engineering  
National Institute of Technology, Patna

- GitHub: [kshitijsandelya](https://github.com/kshitijsandelya)
- LinkedIn: [kshitijsandelya](https://www.linkedin.com/in/kshitijsandelya/)
