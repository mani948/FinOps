# FinOpsFlow Day 6 – Exploratory Data Analysis (EDA) Report

> [!IMPORTANT]
> **Synthetic Data Notice:** All figures in this report are calculated from FinOpsFlow's synthetic sample datasets (`aws_billing_sample.csv` and `azure_billing_sample.csv`) and do **not** represent real AWS or Microsoft Azure customer expenditure.

## 1. Dataset Overview & Descriptive Statistics

- **Valid Records Analyzed:** 36
- **Date Range:** 2026-10-01 to 2026-12-11
- **Currency:** USD
- **Combined Total Expenditure:** $1,687.43
- **Mean Line-Item Cost:** $46.87
- **Median Line-Item Cost:** $47.93
- **Minimum Line-Item Cost:** $3.10
- **Maximum Line-Item Cost:** $91.50

## 2. Cloud Provider Cost Comparison (AWS vs Azure)

| cloud_provider | record_count | total_cost | mean_cost | median_cost | min_cost | max_cost | cost_share_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AWS | 18 | 922.03 | 51.22 | 54.53 | 4.2 | 91.5 | 54.64 |
| Azure | 18 | 765.4 | 42.52 | 44.0 | 3.1 | 80.3 | 45.36 |

## 3. Service-Wise Cloud Expenditure

| cloud_provider | service_name | record_count | total_cost | mean_cost | total_usage | cost_share_pct |
| --- | --- | --- | --- | --- | --- | --- |
| AWS | Amazon EC2 | 6 | 345.58 | 57.6 | 3188.0 | 20.48 |
| Azure | Virtual Machines | 6 | 295.6 | 49.27 | 2900.0 | 17.52 |
| AWS | Amazon CloudFront | 3 | 236.3 | 78.77 | 2780.0 | 14.0 |
| AWS | Amazon RDS | 3 | 210.0 | 70.0 | 1500.0 | 12.44 |
| Azure | Azure SQL Database | 3 | 201.6 | 67.2 | 1440.0 | 11.95 |
| Azure | Azure App Service | 3 | 163.8 | 54.6 | 2184.0 | 9.71 |
| AWS | Amazon S3 | 3 | 115.0 | 38.33 | 5000.0 | 6.82 |
| Azure | Azure Blob Storage | 3 | 93.0 | 31.0 | 4650.0 | 5.51 |
| AWS | AWS Lambda | 3 | 15.15 | 5.05 | 9050000.0 | 0.9 |
| Azure | Azure Functions | 3 | 11.4 | 3.8 | 6600000.0 | 0.68 |

## 4. Expenditure by Region

| cloud_provider | region | record_count | total_cost | mean_cost | cost_share_pct |
| --- | --- | --- | --- | --- | --- |
| AWS | us-east-1 | 9 | 397.33 | 44.15 | 23.55 |
| Azure | eastus | 9 | 337.6 | 37.51 | 20.01 |
| AWS | global | 3 | 236.3 | 78.77 | 14.0 |
| Azure | westeurope | 6 | 226.2 | 37.7 | 13.41 |
| AWS | ap-south-1 | 3 | 210.0 | 70.0 | 12.44 |
| Azure | centralindia | 3 | 201.6 | 67.2 | 11.95 |
| AWS | eu-west-1 | 3 | 78.4 | 26.13 | 4.65 |

## 5. Monthly Expenditure Trends

| billing_month | cloud_provider | record_count | total_cost |
| --- | --- | --- | --- |
| 2026-10 | AWS | 6 | 293.35 |
| 2026-10 | Azure | 6 | 245.3 |
| 2026-11 | AWS | 6 | 305.27 |
| 2026-11 | Azure | 6 | 253.35 |
| 2026-12 | AWS | 6 | 323.41 |
| 2026-12 | Azure | 6 | 266.75 |

### Combined Monthly Totals

| billing_month | total_cost |
| --- | --- |
| 2026-10 | 538.65 |
| 2026-11 | 558.62 |
| 2026-12 | 590.16 |

## 6. Key Observations (From Synthetic Sample Data)

1. **Provider Split:** AWS accounts for **$922.03** (54.64%) of total sample expenditure, compared to Azure at **$765.40** (45.36%).
2. **Highest-Cost Service:** `Amazon EC2` (AWS) has the highest cumulative spend at **$345.58** (20.48% of total spend).
3. **Line-Item Cost Spread:** Across all 36 records, line-item costs range from **$3.10** to **$91.50** (mean **$46.87**, median **$47.93**).
4. **Monthly Progression:** Combined monthly sample spend across the three available months moves from 2026-10 ($538.65), 2026-11 ($558.62), 2026-12 ($590.16).

## 7. Saved Visualizations

- Static Matplotlib Charts (`reports/figures/`):
  - `reports/figures/provider_cost_comparison.png`
  - `reports/figures/service_cost_distribution.png`
  - `reports/figures/monthly_expenditure_trend.png`
  - `reports/figures/top_services_by_expenditure.png`
- Interactive Plotly Charts (`reports/interactive/`):
  - `reports/interactive/provider_cost_comparison.html`
  - `reports/interactive/service_cost_distribution.html`
  - `reports/interactive/monthly_expenditure_trend.html`
  - `reports/interactive/top_services_by_expenditure.html`
