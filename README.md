# Zippto Night Owl 🌙

### Are late-night orders creating sustainable contribution margin?

**Live dashboard:** [Open the Zippto Night Owl dashboard](https://zippto-midnight-insights.streamlit.app/)<br>
**Source code:** [GitHub repository](https://github.com/priyanshuranjan02/Zippto-Night-Owl)

Zippto Night Owl is a completed analytics project on the financial and operational performance of midnight-to-4 AM grocery delivery across four Indian cities. It combines a validated data-cleaning workflow, DuckDB and SQL business analysis, a randomized free-delivery experiment, and an interactive Streamlit dashboard to inform an executive decision about night operations.

## Business problem

Zippto launched midnight-to-4 AM delivery and tested free delivery with randomly assigned customers. Leadership needed to understand whether night demand could support sustainable contribution margin, how unit economics differed by city, and whether the promotion created enough incremental value to justify its cost.

The analysis covers a 16-week source dataset and focuses operating comparisons on the eight-week post-launch period beginning 28 September 2026. Night is defined as 00:00–04:00 IST.

## Project objectives

- Assess data quality and build a validated, reproducible cleaning workflow.
- Compare post-launch night and day demand, service levels, refunds, and contribution margin.
- Identify hourly and city-level unit economics and customer repeat behaviour.
- Answer the 12 supplied business questions with SQL.
- Estimate the free-delivery experiment's effect on demand and contribution, including uncertainty and changes over time.
- Deliver an interactive dashboard using privacy-safe aggregate exports.
- Translate the evidence into an executive recommendation and document analytical judgment and limitations.

## Completed milestones

1. **Dataset inspection:** inventoried source tables, business definitions, timestamp conventions, and data-quality risks.
2. **Data quality and cleaning:** normalized city names and timestamps, removed duplicate and test rows, linked refunds, and validated the cleaned outputs.
3. **Business-question analysis:** implemented and exported SQL answers for all 12 business questions.
4. **Unit economics:** calculated contribution margin by hour band and city, including rider, packaging, and night-store costs.
5. **Experiment evaluation:** analyzed all 42,000 assigned users, estimated treatment effects with confidence intervals and statistical tests, and assessed weekly effects and adjusted sensitivity.
6. **Dashboard delivery:** exported aggregate dashboard data and deployed the interactive Streamlit dashboard publicly.
7. **Executive decision and governance:** completed the CFO Decision Memo and AI Judgment report with recommendations, verification practices, and limitations.

## Key findings

Across the eight-week post-launch period:

- Night accounted for **16.89%** of delivered orders: **29,343 of 173,726**.
- Fully loaded contribution margin was **−₹24.36 per night order** (total **−₹7.15 lakh**), compared with **+₹94.88 per day order** (total **+₹1.37 crore**).
- Night average order value was **₹475.08**, versus **₹575.30** during the day. Night refunds were **2.72%**, versus **1.81%**. Night on-time delivery was **80.31%**, versus **66.58%**.
- All four cities had negative night contribution margin per order: Bengaluru **−₹4.69**, Mumbai **−₹12.34**, Gurugram **−₹53.49**, and Hyderabad **−₹54.67**. Bengaluru was closest to break-even; Gurugram had the largest total night loss (**₹2.80 lakh**).
- Before night-store operating costs, variable contribution was positive at **₹45.87 per night order**. Including **₹20.61 lakh** in night-store costs produced the overall night loss.

See the [CFO Decision Memo](reports/CFO_DECISION_MEMO.md) for the management recommendation and detail, and the [data quality report](docs/DATA_QUALITY_REPORT.md) for cleaning and validation decisions.

## Free-delivery experiment

The randomized, eight-week experiment assigned **42,000 customers**: 20,902 to control and 21,098 to free delivery. All assigned customers, including those with zero night orders, remain in the assigned-user denominator.

- Night orders per assigned user increased from **0.6501** to **0.7467**, a **14.85% lift** (difference **+0.09658**, 95% CI **+0.0676 to +0.1264**, *p* < 0.001).
- Conversion rose by **0.35 percentage points**, but the result was not statistically significant (95% CI **−0.43 to +1.14 pp**, *p* = 0.377).
- Night AOV rose by **₹0.99**, also not statistically significant (95% CI **−₹4.21 to +₹6.18**, *p* = 0.706).
- Variable contribution margin fell by **₹12.73 per assigned user** (95% CI **−₹14.35 to −₹11.11**, *p* < 0.001). This is the primary incremental profitability measure.
- The order-frequency advantage faded across the experiment and was effectively zero in week eight. The pattern is consistent with a novelty effect, but does not prove novelty is the only explanation.

The fully loaded contribution comparison also declined by **₹19.43 per assigned user**, but it allocates shared night-store costs and is an accounting comparison, not a separate causal estimate of fixed-cost changes. The evidence supports discontinuing blanket free delivery and testing targeted incentives only when incremental contribution is measured. Full methods and limitations are in the [experiment analysis](reports/experiment_analysis/EXPERIMENT_ANALYSIS.md).

## Dashboard

The [live dashboard](https://zippto-midnight-insights.streamlit.app/) provides four tabs:

- **Executive Overview:** operating snapshot and high-level night-versus-day performance.
- **City Economics:** city-level operating metrics and contribution economics, with city filters.
- **Free-Delivery Experiment:** assigned-user group comparisons, statistical effects, and weekly treatment patterns. This remains an all-city randomized analysis when operational city filters are changed.
- **Methodology:** metric definitions, interpretation notes, and data lineage.

The dashboard reads committed aggregate CSV exports. Its KPIs and experiment results come from deterministic DuckDB, Pandas, and statistical-analysis outputs; an AI model does not calculate dashboard metrics or alter conclusions.

## Technology and architecture

- **Python:** data loading, cleaning, validation, exports, and experiment analysis.
- **Pandas and NumPy:** data preparation and numeric analysis.
- **DuckDB and SQL:** local analytical database, reusable views, business questions, and unit economics.
- **SciPy and Statsmodels:** hypothesis tests, confidence intervals, regression sensitivity, and weekly analysis.
- **Plotly and Streamlit:** interactive charts and the public dashboard.
- **GitHub and Streamlit Community Cloud:** source hosting and dashboard deployment.

```text
Local raw source files
        ↓
Python cleaning and validation
        ↓
Local DuckDB analytical database
        ↓
SQL business and unit-economics views + experiment analysis
        ↓
Aggregated dashboard CSV exports
        ↓
Public Streamlit dashboard
```

## Repository structure

```text
.
├── dashboard/
│   ├── app.py
│   ├── data/                 # Aggregate CSVs used by the public dashboard
│   └── requirements.txt
├── data/
│   ├── raw/                  # Local source data; excluded from Git
│   └── processed/            # Local row-level outputs and DuckDB; excluded from Git
├── docs/
│   ├── DATASET_INSPECTION.md
│   └── DATA_QUALITY_REPORT.md
├── notebooks/                # Reserved for notebooks; currently no tracked notebooks
├── reports/
│   ├── business_answers/     # SQL answer exports
│   ├── experiment_analysis/  # Experiment report and aggregate outputs
│   ├── AI_JUDGMENT.md
│   └── CFO_DECISION_MEMO.md
├── sql/
│   ├── 01_clean_analytics.sql
│   ├── 02_business_questions.sql
│   ├── 03_unit_economics.sql
│   └── 04_experiment_analysis.sql
├── src/                      # Cleaning, database, analysis, and export modules
├── tests/                    # Data-cleaning and experiment-analysis tests
├── .gitignore
├── pytest.ini
├── README.md
└── requirements.txt
```

## Reproducibility

The full analysis requires the raw source files described in the [dataset inspection](docs/DATASET_INSPECTION.md) to be supplied locally under `data/raw/`. Customer- and order-level source files are intentionally excluded from Git and are not distributed in this repository.

From the repository root, install the declared dependency ranges and run the project pipeline in order:

```bash
python -m pip install -r requirements.txt
python -m src.run_data_quality
python -m src.database
python -m src.run_sql
python -m src.run_business_questions
python -m src.run_experiment_sql
python -m src.experiment_analysis
python -m src.export_dashboard_data
streamlit run dashboard/app.py
```

The cleaning runner writes row-level files and validation output under `data/processed/`. The database runner builds `data/processed/zippto_analytics.duckdb`; SQL and experiment runners create analysis outputs, and the export runner refreshes aggregate CSVs under `dashboard/data/`. Generated local data and the analytical database remain excluded from Git. The dashboard can be run from the committed aggregate exports without the local database.

## Data privacy

Raw customer/order-level data, processed row-level datasets, and the local DuckDB analytical database are not published in this repository. The dashboard consumes aggregate CSV exports stored under `dashboard/data/`; do not add raw data, row-level exports, credentials, or secrets to Git.

## Project status

**Complete and publicly deployed.** The analysis, dashboard, executive decision memo, and AI Judgment report are delivered. The management recommendation is to avoid expanding the current night model or continuing blanket free delivery until a controlled operational redesign demonstrates positive fully loaded contribution margin.

## Reports

- [CFO Decision Memo](reports/CFO_DECISION_MEMO.md)
- [AI Judgment & Analytical Governance](reports/AI_JUDGMENT.md)
- [Free-Delivery Experiment Analysis](reports/experiment_analysis/EXPERIMENT_ANALYSIS.md)
- [Data Quality Report](docs/DATA_QUALITY_REPORT.md)
- [Dataset Inspection](docs/DATASET_INSPECTION.md)
