# FinOpsFlow Day 7 – Cloud Cost Analysis Report

> [!IMPORTANT]
> **Synthetic Data Notice:** All expenditure figures below are calculated from FinOpsFlow's synthetic sample datasets (`aws_billing_sample.csv` and `azure_billing_sample.csv`) and do **not** represent actual AWS or Microsoft Azure customer bills.

## 1. Executive Cost Summary

- **Currency:** USD
- **Total Cloud Expenditure:** $1,687.43
- **AWS Expenditure:** $922.03 (54.64% across 18 records)
- **Azure Expenditure:** $765.40 (45.36% across 18 records)
- **AWS vs Azure Difference:** $156.63 (+20.46% relative to Azure)
- **Highest-Cost Service Overall:** `Amazon EC2` (AWS) at $345.58 (20.48% of total spend)

## 2. Provider-Wise Expenditure Comparison

| cloud_provider | record_count | total_cost | mean_cost | median_cost | min_cost | max_cost | cost_share_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AWS | 18 | 922.03 | 51.22 | 54.53 | 4.2 | 91.5 | 54.64 |
| Azure | 18 | 765.4 | 42.52 | 44.0 | 3.1 | 80.3 | 45.36 |

## 3. Service-Wise Expenditure & Percentage Contribution

| rank | cloud_provider | service_name | record_count | total_cost | mean_cost | total_usage | cost_share_pct | cumulative_share_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | AWS | Amazon EC2 | 6 | 345.58 | 57.6 | 3188.0 | 20.48 | 20.48 |
| 2 | Azure | Virtual Machines | 6 | 295.6 | 49.27 | 2900.0 | 17.52 | 38.0 |
| 3 | AWS | Amazon CloudFront | 3 | 236.3 | 78.77 | 2780.0 | 14.0 | 52.0 |
| 4 | AWS | Amazon RDS | 3 | 210.0 | 70.0 | 1500.0 | 12.44 | 64.45 |
| 5 | Azure | Azure SQL Database | 3 | 201.6 | 67.2 | 1440.0 | 11.95 | 76.39 |
| 6 | Azure | Azure App Service | 3 | 163.8 | 54.6 | 2184.0 | 9.71 | 86.1 |
| 7 | AWS | Amazon S3 | 3 | 115.0 | 38.33 | 5000.0 | 6.82 | 92.92 |
| 8 | Azure | Azure Blob Storage | 3 | 93.0 | 31.0 | 4650.0 | 5.51 | 98.43 |
| 9 | AWS | AWS Lambda | 3 | 15.15 | 5.05 | 9050000.0 | 0.9 | 99.32 |
| 10 | Azure | Azure Functions | 3 | 11.4 | 3.8 | 6600000.0 | 0.68 | 100.0 |

## 4. Region-Wise Expenditure

| cloud_provider | region | record_count | total_cost | mean_cost | cost_share_pct |
| --- | --- | --- | --- | --- | --- |
| AWS | us-east-1 | 9 | 397.33 | 44.15 | 23.55 |
| Azure | eastus | 9 | 337.6 | 37.51 | 20.01 |
| AWS | global | 3 | 236.3 | 78.77 | 14.0 |
| Azure | westeurope | 6 | 226.2 | 37.7 | 13.41 |
| AWS | ap-south-1 | 3 | 210.0 | 70.0 | 12.44 |
| Azure | centralindia | 3 | 201.6 | 67.2 | 11.95 |
| AWS | eu-west-1 | 3 | 78.4 | 26.13 | 4.65 |

## 5. Period-Wise Expenditure (Monthly)

| billing_month | aws_cost | azure_cost | total_cost | mom_change | mom_change_pct |
| --- | --- | --- | --- | --- | --- |
| 2026-10 | 293.35 | 245.3 | 538.65 | nan | nan |
| 2026-11 | 305.27 | 253.35 | 558.62 | 19.97 | 3.71 |
| 2026-12 | 323.41 | 266.75 | 590.16 | 31.54 | 5.65 |

## 6. Unusual Cost Change Review

- **Months Analyzed:** 2026-10, 2026-11, 2026-12
- **Review Threshold:** >= 25.0% period-over-period change per service
- **Flagged Unusual Changes:** 0

No individual service crossed the period-over-period threshold in the available 3-month sample. Largest observed service-level month-over-month shifts are listed below for transparency:

| cloud_provider | service_name | billing_month | cost | previous_cost | cost_change | pct_change |
| --- | --- | --- | --- | --- | --- | --- |
| Azure | Azure Functions | 2026-11 | 3.85 | 3.1 | 0.75 | 24.19 |
| AWS | AWS Lambda | 2026-11 | 5.15 | 4.2 | 0.95 | 22.62 |
| Azure | Azure Functions | 2026-12 | 4.45 | 3.85 | 0.6 | 15.58 |
| AWS | AWS Lambda | 2026-12 | 5.8 | 5.15 | 0.65 | 12.62 |
| AWS | Amazon S3 | 2026-11 | 38.64 | 34.5 | 4.14 | 12.0 |

## 7. Methodology & Limitations

1. **Synthetic Sample Scope:** The dataset covers 36 synthetic records across 3 calendar months (`2026-10` to `2026-12`, with December records through `2026-12-11`).
2. **Limited Time Series:** Three monthly data points are sufficient for basic month-over-month deltas, not seasonal baselines or automated anomaly forecasting.
3. **Cost Increases Are Not Errors:** Month-over-month increases may reflect expected workload growth; flagged shifts require operational context before acting.
4. **No Savings Recommendations Invented:** Without utilization/rightsizing telemetry or user-activity counts (to be integrated in later stages), no speculative savings figures are claimed.
