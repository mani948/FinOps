# FinOpsFlow Day 3 – Data Loading & Integration Workflow

## 1. Purpose

The Day 3 integration pipeline combines the separate raw AWS and Microsoft Azure sample billing datasets into a single, validated, analysis-ready table stored in `data/processed/`, while keeping all original files in `data/raw/` untouched.

## 2. Pipeline Architecture

Implemented in [`src/data_integration.py`](../src/data_integration.py), the workflow reuses [`src/data_collection.py`](../src/data_collection.py) instead of duplicating file-loading or configuration logic:

1. **Separate Provider Loading (`load_provider_datasets`):**
   - Calls `load_aws_billing()` and `load_azure_billing()` from `src.data_collection`.
   - Verifies both datasets are accessible and contain at least one row.
2. **Column Standardization (`standardize_column_names`):**
   - Normalizes headers to lowercase `snake_case`.
   - Maps common column aliases (for example `date` -> `billing_date`, `provider` -> `cloud_provider`, `amount` / `unblended_cost` -> `cost`).
3. **Type Alignment & Lineage Preservation (`standardize_billing_dataset`):**
   - Sets `cloud_provider` explicitly (`AWS` or `Azure`) so records remain distinguishable after merging.
   - Preserves original `data_source` (`synthetic_sample`) and records `source_file` (`aws_billing_sample.csv` or `azure_billing_sample.csv`).
   - Casts `billing_date` to `datetime64`, `usage_quantity` and `cost` to `float64`, and trims whitespace on string columns.
4. **Combination & Validation (`integrate_billing_datasets` & `validate_integrated_dataset`):**
   - Concatenates standardized AWS and Azure DataFrames with `pd.concat(..., ignore_index=True)` and sorts stably by `billing_date`, `cloud_provider`, and `service_name`.
   - Verifies total row count equals `len(aws_df) + len(azure_df)` (no dropped or fabricated rows), both providers are present with expected counts, and all unified columns and dtypes match `UNIFIED_COLUMNS`.
5. **Storage & Apache Arrow Interchange (`save_integrated_datasets`):**
   - Writes `data/processed/unified_billing.csv` for easy human inspection.
   - Converts the unified Pandas DataFrame into a strongly typed `pyarrow.Table` (`pa.Table.from_pandas(...)`) and writes `data/processed/unified_billing.parquet`.

## 3. Why Apache Arrow Is Used Here

- **Strong Schema Preservation:** Unlike CSV (where dates and floats turn back into plain text), an Apache Arrow table and Parquet file preserve exact column types (`timestamp`, `double`, `string`).
- **Efficient Cross-Tool Interchange:** Arrow provides a standardized columnar memory format so downstream tools in the FinOpsFlow stack—such as Pandas, PySpark, DuckDB, and Streamlit—can read `data/processed/unified_billing.parquet` quickly without repeated CSV parsing.

## 4. Output Files

| File | Format | Description |
|---|---|---|
| `data/processed/unified_billing.csv` | UTF-8 CSV | Human-readable unified AWS + Azure billing table (36 rows) |
| `data/processed/unified_billing.parquet` | Apache Parquet (via PyArrow) | Columnar, type-preserving unified dataset for analytics & PySpark |

## 5. Running the Integration Pipeline

```powershell
python -m src.data_integration
pytest -v
```
