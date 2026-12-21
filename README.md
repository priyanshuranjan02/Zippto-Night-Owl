# Zippto Night Owl 🌙

### Are Late-Night Orders Making or Losing Money?

An end-to-end Data Analytics project investigating the profitability and business impact of Zippto's midnight-to-4 AM grocery delivery operations.

## Project Overview

Zippto, a 10-minute grocery delivery platform, launched midnight-to-4 AM delivery operations across four cities. A free-delivery experiment was conducted for a randomly assigned half of users.

This project investigates whether late-night operations generate sustainable contribution margins, improve customer retention, and create incremental business value.

## Business Objectives

- Evaluate night versus day order performance.
- Identify city-wise and hourly contribution margins.
- Analyze customer repeat behaviour and refund rates.
- Measure the impact of free delivery through experiment analysis.
- Build an interactive business intelligence dashboard.
- Provide data-driven recommendations to the CFO.

## Dataset

The project uses approximately 300,000 transaction records spanning 16 weeks, alongside customer, store, rider, experiment assignment and operating cost data.

Raw customer-level data will remain local and will not be published in this repository.

## Technology Stack

- **Language:** Python
- **Data Processing:** Pandas, NumPy
- **Analytics & SQL:** DuckDB, SQL
- **Statistical Analysis:** SciPy, Statsmodels
- **Visualization:** Plotly
- **Dashboard:** Streamlit
- **Development:** Jupyter Notebook, VS Code
- **Version Control:** Git and GitHub

## Project Structure

```text
zippto-night-owl/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/
├── src/
├── sql/
├── dashboard/
├── reports/
├── tests/
├── docs/
├── .gitignore
├── README.md
└── requirements.txt
```

## Key Deliverables

1. Data quality assessment and cleaning pipeline.
2. SQL-based analysis of 12 business questions.
3. Contribution margin and unit economics analysis.
4. Free-delivery experiment evaluation.
5. Interactive Streamlit dashboard.
6. Executive CFO decision memo.
7. AI-assisted analytical judgment and validation.

## Project Status

Initial repository setup and dataset inspection planning.

Detailed analysis, cleaning, metric validation and dashboard development are planned development milestones.

## Disclaimer

This project is developed as part of the GoTrust Data Analyst (Gen AI) Build assessment. All conclusions will be based on validated dataset evidence.