# FinOpsFlow Day 11 – Daily Active Users (DAU) Dataset Documentation

> [!IMPORTANT]
> **Synthetic Sample Data Notice:** `data/raw/dau_sample.csv` is a **synthetic sample dataset** created for local development and testing in FinOpsFlow. It does **not** represent real product telemetry or Infotact user activity.

## 1. Dataset Overview & Locations

- **Raw Input:** `data/raw/dau_sample.csv` (61 synthetic rows covering `2026-10-01` through `2026-12-11`, matching all 32 distinct billing dates in `cleaned_billing.parquet`)
- **Processed Row-Level Outputs:**
  - `data/processed/dau_processed.parquet` (Apache Arrow Parquet)
  - `data/processed/dau_processed.csv`
- **Processed Daily Business-Unit Aggregation (for Cost Allocation):**
  - `data/processed/dau_daily_by_business_unit.parquet`
  - `data/processed/dau_daily_by_business_unit.csv`
- **Validation Audit Summary:**
  - `data/processed/dau_validation_summary.json`

## 2. Schema & Column Definitions

| Column Name | Type | Required | Description | Example Values |
|---|---|---|---|---|
| `date` | Date (`YYYY-MM-DD`) | Yes | Activity date aligned to `billing_date` in `cleaned_billing.parquet` | `2026-10-01`, `2026-12-11` |
| `business_unit` | String | Yes | Standardized business-unit identifier | `core_platform`, `release_qa`, `platform_rnd` |
| `environment` | String | Optional (mapped if omitted) | Billing environment key enabling direct joins with billing data | `production`, `staging`, `development` |
| `user_category` | String | Optional (defaults to `unspecified`) | User segment / tier | `Free`, `Premium`, `Internal` |
| `daily_active_users` | Integer (`>= 0`) | Yes | Synthetic count of active users on that date & segment | `820`, `155`, `28` |
| `data_source` | String | Optional | Provenance label identifying synthetic data | `synthetic_sample` |

## 3. Billing Compatibility & Business-Unit Mapping

FinOpsFlow's validated billing dataset (`data/processed/cleaned_billing.parquet`) stores `billing_date` and `environment` (`production`, `staging`, `development`). To preserve existing billing normalization logic untouched while enabling shared infrastructure cost allocation, the DAU pipeline maps business units to environments cleanly:

| Business Unit (`business_unit`) | Billing Environment (`environment`) | Intended Workload Scope |
|---|---|---|
| `core_platform` | `production` | Customer-facing Free and Premium workloads |
| `release_qa` | `staging` | Pre-release QA and staging validation |
| `platform_rnd` | `development` | Internal engineering and development sandboxes |

## 4. Processing & Validation with DuckDB

Implemented in [`src/dau_integration.py`](../src/dau_integration.py):

1. **DuckDB CSV Ingestion (`load_dau_csv`):** Reads `data/raw/dau_sample.csv` via `read_csv(..., all_varchar=true)` so malformed dates or non-numeric counts are caught explicitly instead of silently failing.
2. **Validation Rules (`validate_dau_dataframe`):**
   - Strict `YYYY-MM-DD` date parsing (`invalid_date_records`)
   - Whole non-negative integer check for `daily_active_users` (`invalid_user_count_records`)
   - Allowed `business_unit` verification (`invalid_business_unit_records`)
   - Missing value audit across all columns via `inspect_missing_values`
   - Duplicate detection on natural key `(date, business_unit, user_category)` (`duplicate_records`)
3. **DuckDB Aggregation (`aggregate_dau_with_duckdb`):** Uses DuckDB SQL (`GROUP BY date, business_unit, environment`) to compute `total_daily_active_users`, `free_dau`, `premium_dau`, and `internal_dau`.
4. **Join Compatibility Verification (`verify_billing_dau_join_with_duckdb`):** Executes a DuckDB `LEFT JOIN` between `cleaned_billing.parquet` and `dau_daily` on `(billing_date = date AND environment = environment)` to confirm `100%` billing join coverage (`36 / 36` rows).

## 5. Assumptions & Limitations

- DAU numbers are synthetic estimates generated to match the sample billing calendar (`32` billing dates across Oct–Dec 2026) and should not be interpreted as real traffic.
- Multi-tier `user_category` rows (`Free`, `Premium`) on the same date and business unit are summed in `dau_daily_by_business_unit` for allocation readiness.
- Existing Day 1–10 billing normalization modules remain unmodified as required.
