# FinOpsFlow Day 5 – Data Validation & Quality Rules

## 1. Purpose

Before running exploratory data analysis (EDA) or calculating FinOps KPIs (such as **Cost per Premium User**), [`src/data_validation.py`](../src/data_validation.py) verifies that the cleaned dataset (`data/processed/cleaned_billing.parquet`) satisfies structural, type, domain, currency, and uniqueness rules.

## 2. Validation Rules

| Rule | Severity | Condition Checked | Behavior on Failure |
|---|---|---|---|
| Required Columns | `error` | All columns in `REQUIRED_COLUMNS` are present | Reported in `missing_required_columns` |
| Mandatory Values | `error` | Non-null, non-blank values in all `REQUIRED_COLUMNS` | Flagged as `missing_mandatory_value` |
| Billing Date Format | `error` | `datetime64` (non-`NaT`) or valid `YYYY-MM-DD` string | Flagged as `invalid_billing_date` |
| Numeric Cost & Usage | `error` | `cost` and `usage_quantity` parse cleanly as numbers | Flagged as `non_numeric_cost` / `non_numeric_usage` |
| Negative Values | `error` | `cost < 0` or `usage_quantity < 0` | Flagged for review (never silently deleted) |
| Suspicious Zero Patterns | `warning` | `cost == 0` with `usage > 0`, or `cost > 0` with `usage == 0` | Flagged with `needs_review=True` for manual review |
| Cloud Provider Names | `error` | `cloud_provider` matches `cloud_providers` in `config.yaml` (`AWS`, `Azure`) | Flagged as `invalid_cloud_provider` |
| Currency Consistency | `error` | `currency` matches `project.currency` (`USD`) with no mixed currencies | Flagged as `inconsistent_currency` |
| Business Key Uniqueness | `error` | Unique on `(billing_date, cloud_provider, service_name, region, environment)` | Flagged as `duplicate_business_key` |

## 3. Non-Destructive Review Policy

- Invalid and suspicious records are **never automatically deleted** during validation.
- Instead, `validate_billing_data()` annotates each row with `is_valid`, `needs_review`, and `validation_issues`, and records full details inside the data quality reports.

## 4. Generated Reports

Running `python -m src.data_validation` writes both reports to `reports/`:
- `reports/data_quality_report.json`
- `reports/data_quality_report.md`
