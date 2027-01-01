# FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine

---

## 1. Title Page

- **Project Title:** FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine
- **Subtitle:** Turning Multi-Cloud Spending Data into Actionable Business Intelligence
- **Submitted By:** Gudala Manikanta
- **Internship Role:** Data Associate L1 Intern
- **Domain:** Data Analytics
- **Organization:** Infotact Solutions
- **Repository:** https://github.com/mani948/FinOps
- **Project Duration:** 05 December 2026 – 05 January 2027

---

## 2. Abstract

Organizations operating across multiple cloud providers often manage fragmented billing files from Amazon Web Services (AWS) and Microsoft Azure while lacking visibility into how infrastructure expenditure scales relative to active and paying users. **FinOpsFlow** is an end-to-end, modular Python analytics platform and interactive Streamlit dashboard developed during the Data Analytics Internship at Infotact Solutions. The system ingests, standardizes, cleans, validates, and analyzes multi-cloud billing records and aligns them with monthly user activity metrics to compute **Cost per Premium User** and **Cost per Active User**.

Evaluated on clearly labelled synthetic sample datasets (`36` validated billing records across `2026-10` to `2026-12` in `USD` and `3` monthly user-activity summaries), FinOpsFlow demonstrates a transparent pipeline backed by Apache Arrow Parquet storage, Matplotlib and Plotly visualizations, and an automated `pytest` verification suite.

---

## 3. Introduction

Cloud computing shifts capital expenditure into variable operational expenditure, making continuous FinOps governance essential. Without standardized pipelines, analysts spend manual effort reconciling AWS and Azure spreadsheets instead of evaluating service cost concentration or unit economics. FinOpsFlow establishes a reproducible, beginner-friendly analytics workflow that converts raw billing CSV files into validated Parquet datasets, analytical reports, and an interactive Streamlit web dashboard.

---

## 4. Problem Statement

1. **Multi-Cloud Schema Fragmentation:** AWS and Azure billing exports differ in naming conventions, resource categories, and reporting formats.
2. **Data Quality & Currency Risks:** Missing financial figures, exact or business-key duplicate lines, inconsistent date strings, and mixed currencies can invalidate cost reports if handled silently.
3. **Disconnected Cost & User Metrics:** Viewing total cloud bills in isolation does not measure unit efficiency—such as **Cost per Premium User**—as a product's customer base grows.

---

## 5. Objectives

- Collect and structure AWS and Microsoft Azure billing datasets alongside user activity metrics.
- Integrate both cloud providers into a unified, strongly typed schema using Pandas and Apache Arrow.
- Clean and validate records with explicit audit reporting and zero arbitrary imputation of missing costs.
- Perform Exploratory Data Analysis (EDA) across providers, services, regions, and months.
- Compute provider-wise totals, Pareto service shares, and period-over-period cost changes.
- Calculate **Cost per Premium User** and **Cost per Active User** safely across matching billing periods.
- Build an interactive Streamlit dashboard with multi-dimension filters and live KPI updates.

---

## 6. Existing System and Proposed System

### Existing Manual Approach
- Analysts inspect disconnected AWS and Azure spreadsheets manually.
- Ad-hoc spreadsheet formulas risk silent errors from duplicate rows, unstandardized dates, or division-by-zero when user counts are zero or missing.
- No automated testing or reproducible end-to-end execution exists.

### Proposed System (FinOpsFlow)
- **Modular Python Pipeline (`main.py` + `src/`):** Separates collection, integration, cleaning, validation, EDA, cost analysis, and unit economics into reusable, unit-tested modules.
- **Typed Interchange:** Uses Apache Arrow (`pyarrow`) Parquet files between pipeline stages to preserve `datetime64` and `float64` schemas.
- **Non-Destructive Validation:** Flags invalid or suspicious records (`is_valid`, `needs_review`, `validation_issues`) rather than silently deleting them.
- **Interactive Streamlit UI (`dashboard/app.py`):** Delivers dynamic KPI cards, filters, Plotly charts, calculated insights, and tabular previews on a single screen.

---

## 7. System Architecture

```text
[Raw CSVs: AWS, Azure, User Activity]
                 |
                 v
  1. Data Collection (src/data_collection.py)
                 |
                 v
  2. Data Loading & Integration (src/data_integration.py) --> data/processed/unified_billing.parquet
                 |
                 v
  3. Data Cleaning (src/data_cleaning.py)                 --> data/processed/cleaned_billing.parquet
                 |
                 v
  4. Data Validation (src/data_validation.py)             --> reports/data_quality_report.*
                 |
                 v
  5. Exploratory Data Analysis (src/eda_analysis.py)      --> reports/eda_report.md + charts
                 |
                 v
  6. Cloud Cost Analysis (src/cost_analysis.py)           --> reports/cost_analysis_report.md + tables
                 |
                 v
  7. Unit Economics (src/unit_economics.py)               --> data/processed/unit_economics_monthly.csv
                 |
                 v
  8. Interactive Dashboard (dashboard/app.py)             --> Live Streamlit UI + Plotly Charts
```

---

## 8. Technologies Used

### Implemented in v1.0
- **Python 3.13:** Core programming language across `src/`, `main.py`, `dashboard/`, and `tests/`.
- **Pandas & NumPy:** Tabular transformations, cleaning, grouping, period alignment, and descriptive statistics.
- **Apache Arrow (`pyarrow`):** Columnar `pa.Table` conversion and Parquet persistence (`unified_billing.parquet`, `cleaned_billing.parquet`).
- **Matplotlib & Plotly:** Static PNG figures (`reports/figures/`), standalone HTML charts (`reports/interactive/`), and live dashboard charts (`dashboard/charts.py`).
- **Streamlit:** Interactive web dashboard (`dashboard/app.py`) and `AppTest` UI testing.
- **PyYAML & Pytest:** Project configuration (`config.yaml`) and automated verification (`tests/`).
- **python-pptx:** Programmatic generation of the project review slide deck (`reports/FinOpsFlow_Final_Presentation.pptx`).
- **Git & GitHub:** Version control and repository hosting.

### Planned / Not Yet Implemented in v1.0
- **PySpark** and **SQL:** Included in `requirements.txt` and target architecture for future big-data CUR processing and SQL warehouse querying; not implemented in the current v1.0 codebase.

---

## 9. Methodology

1. **Non-Destructive Raw Storage:** Original sample files in `data/raw/` remain untouched; processed artifacts are written to `data/processed/`.
2. **Strict Missing-Cost & Currency Guardrails:** Missing critical financial fields (`cost`, `usage_quantity`, `billing_date`, `currency`) are quarantined rather than arbitrarily imputed, and mixed currencies raise explicit errors without a documented FX rate.
3. **Business-Key Uniqueness:** Validation checks uniqueness on `(billing_date, cloud_provider, service_name, region, environment)` in addition to exact-row deduplication.
4. **Safe Unit Economics Division:** `safe_divide_metric()` returns `None`/`NaN` when `premium_users <= 0` or missing, preventing `ZeroDivisionError` or `inf` outputs.

---

## 10. Implementation Details

- **Configuration:** [config.yaml](../config.yaml) defines paths (`data/raw`, `data/processed`, `reports`, `docs`), allowed providers (`AWS`, `Azure`), currency (`USD`), and primary KPI (`cost_per_premium_user`).
- **Core Modules (`src/`):** `data_collection.py`, `data_integration.py`, `data_cleaning.py`, `data_validation.py`, `eda_analysis.py`, `cost_analysis.py`, and `unit_economics.py`.
- **Pipeline Orchestrator:** `main.py` connects all six processing and analysis stages sequentially.
- **Dashboard (`dashboard/`):** `app.py`, `data_loader.py`, and `charts.py` reuse `src/` functions directly with zero duplicated business logic.

---

## 11. Results and Screenshots

> **Synthetic Data Disclaimer:** All numbers below come from FinOpsFlow's synthetic sample datasets (`36` billing rows and `3` monthly user-activity rows for `2026-10` through `2026-12` in `USD`) and do not represent actual AWS or Azure customer bills.

### Quantitative Summary
- **Data Quality & Cleaning:** `36` original rows -> `0` missing values, `0` duplicates, `0` invalid records -> `36` valid records (`100%` USD).
- **Total Cloud Expenditure:** **`$1,687.43`** (`AWS: $922.03` / `54.64%`; `Azure: $765.40` / `45.36%`).
- **Highest-Cost Services:** `Amazon EC2` (`$345.58`, `20.48%`), `Virtual Machines` (`$295.60`, `17.52%`), `Amazon CloudFront` (`$236.30`, `14.00%`), `Amazon RDS` (`$210.00`, `12.44%`), `Azure SQL Database` (`$201.60`, `11.95%`).
- **Monthly Spend Trend:** `2026-10`: `$538.65` -> `2026-11`: `$558.62` (`+3.71%`) -> `2026-12`: `$590.16` (`+5.65%`).
- **Unit Economics (`Cost per Premium User`):**
  - `2026-10`: `$538.65 / 180` = **`$2.99`** (`$0.45` per active user)
  - `2026-11`: `$558.62 / 210` = **`$2.66`** (`$0.41` per active user)
  - `2026-12`: `$590.16 / 250` = **`$2.36`** (`$0.39` per active user)
  - **Blended 3-Month Rate:** `$1,687.43 / 640 premium user-months` = **`$2.64`**

### Key Visual Outputs & Dashboard Screenshots

![Provider Cost Comparison](figures/provider_cost_comparison.png)

![Service Cost Concentration Pareto](figures/cost_concentration_pareto.png)

![Cloud Cost vs Premium Users](figures/cloud_cost_vs_premium_users.png)

![Cost per Premium User Trend](figures/cost_per_premium_user_trend.png)

![Live Streamlit Dashboard Overview](figures/dashboard_overview.png)

![Live Streamlit Dashboard Charts & Insights](figures/dashboard_charts.png)

---

## 12. Testing and Validation

Automated verification is implemented in `tests/` using `pytest` and Streamlit's `AppTest`:
- `test_data_collection.py` — File loading, required columns, empty/missing CSV handling, provider checks.
- `test_data_integration.py` — Separate loading, alias normalization, type alignment, lossless concatenation, Arrow Parquet round-trip.
- `test_data_cleaning.py` — Missing optional metadata handling, negative/missing cost quarantine, deduplication, mixed-currency rejection.
- `test_data_validation.py` — Mandatory fields, ISO dates, numeric bounds, suspicious zero patterns, business-key duplicates.
- `test_eda_analysis.py` — Descriptive statistics, provider/service/region/monthly aggregations, chart/report generation.
- `test_cost_analysis.py` — Provider totals, cumulative service shares, MoM deltas, spike detection, short-history handling.
- `test_unit_economics.py` — Safe division, `0`/missing user handling, period alignment, exact `Cost per Premium User` math.
- `test_dashboard.py` — Dataset fallbacks, filter recalculation, Plotly builders, and live Streamlit `AppTest` KPI reactivity.
- `test_end_to_end_pipeline.py` — Full `main.run_full_pipeline()` verification across all 6 stages.

**Observed Test Execution:** All **51 tests** in `pytest -v` passed on the final codebase (re-verified after all edits).

---

## 13. Conclusion

FinOpsFlow delivers a clean, modular, and thoroughly tested cloud cost intelligence workflow tailored for multi-cloud FinOps analysis. By enforcing data quality checks, preserving Arrow-typed schemas, avoiding arbitrary missing-cost imputation, and connecting cloud spend directly to **Cost per Premium User**, the platform transforms raw billing records into clear executive KPIs and interactive visualizations.

---

## 14. Future Scope

1. Connect to live **AWS Cost & Usage Reports (CUR)** and **Microsoft Azure Cost Management** APIs using secure credential management.
2. Implement the planned **PySpark** and **SQL** layers for distributed multi-million-row CUR ingestion and analytical querying.
3. Add explicit **multi-currency FX conversion** tables with documented exchange rates.
4. Introduce **per-tenant resource tagging** to attribute shared infrastructure costs accurately by customer segment.
5. Add automated **unit-cost spike alerts** and budget threshold notifications.

---

## 15. References

- FinOps Foundation – FinOps Framework & Unit Economics Concepts (https://www.finops.org/)
- Pandas Documentation (https://pandas.pydata.org/docs/)
- Apache Arrow / PyArrow Documentation (https://arrow.apache.org/docs/python/)
- Plotly Python Graphing Library (https://plotly.com/python/)
- Streamlit Documentation (https://docs.streamlit.io/)
