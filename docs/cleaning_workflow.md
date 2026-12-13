# FinOpsFlow Day 4 – Data Cleaning & Preprocessing Workflow

## 1. Objective

The Day 4 cleaning pipeline validates and preprocesses the integrated multi-cloud billing dataset (`data/processed/unified_billing.parquet`) created on Day 3 so that Exploratory Data Analysis (EDA) and unit economics calculations run on reliable, consistent records—without altering raw inputs or fabricating missing financial figures.

## 2. Module & Outputs

Implemented in [`src/data_cleaning.py`](../src/data_cleaning.py):

- **Input:** `data/processed/unified_billing.parquet` (raw files in `data/raw/` remain untouched).
- **Cleaned Outputs (saved in `data/processed/`):**
  - `data/processed/cleaned_billing.csv` (dates formatted as `YYYY-MM-DD`)
  - `data/processed/cleaned_billing.parquet` (Apache Arrow-backed Parquet preserving `datetime64` and `float64` dtypes)
  - `data/processed/cleaning_summary.json` (audit metrics from `CleaningSummary`)

## 3. Cleaning Rules & Decisions

### A. Missing Value Handling
Columns are separated into **critical** financial/identity fields and **optional** descriptive metadata:

1. **Critical columns (`billing_date`, `cloud_provider`, `service_name`, `usage_quantity`, `cost`, `currency`):**
   - Missing or blank values are **never** replaced with arbitrary defaults (such as `0` or mean/median cost), because fabricating billing amounts would distort FinOps metrics.
   - Rows missing any critical field are isolated into `invalid_df`, counted in `invalid_records`, and excluded from `cleaned_df` with full transparency in the cleaning summary.
2. **Optional metadata columns (`usage_unit`, `region`, `environment`, `data_source`, `source_file`):**
   - Missing or blank values are imputed with `"unknown"` so valid billing rows are not discarded unnecessarily due to missing tags or metadata.

### B. Duplicate Record Detection
- Only **exact duplicate rows** across all columns (`duplicated(keep="first")`) are removed and counted in `duplicate_records`.
- Distinct billing line items occurring on the same `billing_date` (for example, different services, regions, or environments) are preserved.

### C. Data Type & Date Standardization
- `billing_date` is parsed with `pd.to_datetime(..., errors="coerce", format="mixed")` to handle inconsistent date strings and standardize outputs to `datetime64[ns]` (and `YYYY-MM-DD` in CSV). Unparseable dates are flagged as invalid rather than guessed.
- `usage_quantity` and `cost` are coerced to `float64`. Any non-numeric value or negative amount (`< 0`) is counted in `invalid_records`. Valid `$0.00` free-tier records (`>= 0`) are preserved.
- Text columns have leading/trailing whitespace stripped.

### D. Currency Consistency Policy
- `check_currency_consistency` normalizes currency codes to uppercase and validates against `project.currency` from `config.yaml` (`USD`).
- If multiple currencies or an unexpected currency appear, the pipeline raises a `ValueError` rather than combining incompatible monetary amounts without an explicit conversion method and documented exchange rate.

## 4. Cleaning Summary Metrics

Every run outputs a `CleaningSummary` reporting:
- `original_row_count`
- `missing_values_total` & `missing_values_by_column`
- `duplicate_records`
- `invalid_records`
- `final_cleaned_row_count`
- `currencies_found` & `currency_consistent`

## 5. How to Run

```powershell
python -m src.data_cleaning
pytest -v
```
