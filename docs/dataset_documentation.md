# FinOpsFlow Billing Dataset Documentation

> [!IMPORTANT]
> **Synthetic Sample Data Notice:** Both datasets currently stored in `data/raw/` are **100% synthetic sample datasets** created solely for local development, testing, and learning. They do **not** represent real Amazon Web Services (AWS) or Microsoft Azure customer accounts, pricing contracts, or actual cloud expenditure.

## 1. Dataset Sources & Files

| Dataset | File Path | Format | Rows | Source Type |
|---|---|---|---|---|
| AWS Sample Billing | `data/raw/aws_billing_sample.csv` | UTF-8 CSV (comma-delimited, header row) | 18 | Synthetic sample generated for FinOpsFlow |
| Azure Sample Billing | `data/raw/azure_billing_sample.csv` | UTF-8 CSV (comma-delimited, header row) | 18 | Synthetic sample generated for FinOpsFlow |

- **Time Range Covered:** `2026-10-01` through `2026-12-11` (3 calendar months: October, November, and December 2026).
- **Credentials / Sensitive Info:** None. No AWS Cost and Usage Report (CUR) credentials, Azure subscription IDs, account numbers, or personally identifiable information (PII) are included.

## 2. Schema & Column Definitions

Both sample datasets share a consistent development schema containing the core required fields plus two context columns (`environment` and `data_source`):

| Column Name | Data Type | Required | Description | Example Values |
|---|---|---|---|---|
| `billing_date` | String (`YYYY-MM-DD`) | Yes | Date of the billing line item in ISO 8601 format | `2026-10-01`, `2026-11-12` |
| `cloud_provider` | String | Yes | Cloud platform name | `AWS`, `Azure` |
| `service_name` | String | Yes | Cloud service generating the usage and cost | `Amazon EC2`, `Azure Blob Storage` |
| `usage_quantity` | Numeric (`float` / `int`) | Yes | Consumed resource amount for the line item | `720`, `1500`, `2500000` |
| `usage_unit` | String | Yes | Unit of measurement for `usage_quantity` | `Hours`, `GB-Month`, `Requests`, `vCore-Hours` |
| `cost` | Numeric (`float`) | Yes | Illustrative synthetic charge for the line item | `86.40`, `74.80` |
| `currency` | String | Yes | Three-letter ISO currency code | `USD` |
| `region` | String | Yes | Cloud region identifier | `us-east-1`, `ap-south-1`, `eastus`, `centralindia` |
| `environment` | String | Optional | Workload environment tag | `production`, `staging`, `development` |
| `data_source` | String | Optional | Explicit provenance marker identifying synthetic data | `synthetic_sample` |

## 3. Assumptions & Limitations

1. **Synthetic Costs:** Monetary amounts in `cost` are illustrative estimates for pipeline testing and do not reflect actual AWS or Azure list prices, reserved instances, savings plans, or enterprise discounts.
2. **Uniform Currency:** All sample records use `USD`, matching the default currency in `config.yaml`. Multi-currency conversion is out of scope for Day 2.
3. **Simplified Granularity:** Real AWS CUR and Azure Cost Management exports contain dozens of nested/provider-specific columns (e.g., `lineItem/UnblendedCost`, `MeterCategory`, `ResourceGroup`). The Day 2 sample files intentionally use a clean, concise structure for initial ingestion and validation.
4. **Raw Data Immutability:** Files in `data/raw/` should remain read-only during pipeline execution. Cleaned and standardized outputs will be written to `data/processed/` in later stages.
5. **User Activity Data:** User metrics (such as active/premium user counts for calculating `Cost per Premium User`) will be collected and integrated in subsequent development stages.
