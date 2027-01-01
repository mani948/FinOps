# FinOpsFlow – Complete Project Documentation

**Project:** FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine  
**Organization:** Infotact Solutions  
**Internship Role:** Data Associate L1 Intern  
**Author:** Gudala Manikanta  
**Repository:** https://github.com/mani948/FinOps  

---

## A. Project Overview

### What FinOpsFlow Is
FinOpsFlow is a modular Python-based Cloud Cost Intelligence and Unit Economics Engine built to ingest, clean, validate, analyze, and visualize multi-cloud billing data from Amazon Web Services (AWS) and Microsoft Azure alongside user activity metrics.

### Why This Project Was Selected
Modern digital products frequently run workloads across multiple cloud providers. While cloud consoles show raw infrastructure bills, finance and engineering teams often struggle to combine multi-cloud invoices into one clean view and connect infrastructure spend to customer growth metrics such as **Cost per Premium User**. FinOpsFlow demonstrates an end-to-end FinOps analytics workflow suitable for data analytics and cloud cost governance roles.

### Problem It Solves
1. **Fragmented Billing Formats:** AWS and Azure billing exports differ in schema, naming, and units.
2. **Data Quality Risks:** Missing financial values, duplicate records, inconsistent dates, and mixed currencies can silently distort cost KPIs.
3. **Lack of Business Context:** Total cloud spend alone does not reveal whether infrastructure costs are scaling efficiently as active and premium users grow.

### Project Objectives
- Load and integrate AWS and Microsoft Azure billing datasets into a unified, type-safe schema.
- Clean and validate billing records with explicit audit reporting and zero silent data fabrication.
- Perform Exploratory Data Analysis (EDA) across providers, services, regions, and monthly periods.
- Conduct cloud cost concentration (Pareto) and month-over-month spend analysis.
- Combine cloud expenditure with user activity counts to calculate **Cost per Premium User** and **Cost per Active User**.
- Deliver an interactive Streamlit dashboard backed by reusable, unit-tested Python modules.

### Scope and Limitations
- **In Scope (v1.0):** Local CSV/Parquet synthetic sample ingestion, modular Python ETL/analytics pipeline (`main.py` + `src/`), automated `pytest` suite, static Matplotlib + interactive Plotly exports, Streamlit dashboard (`dashboard/app.py`), documentation, final report, and presentation deck.
- **Out of Scope (v1.0):** Live AWS Cost Explorer / Azure Cost Management API connections, multi-currency FX conversion, PySpark distributed processing, SQL warehouse querying, and per-tenant resource-tag cost attribution.

---

## B. System Architecture

FinOpsFlow follows an eight-stage linear pipeline where each stage consumes validated outputs from the previous stage without mutating raw datasets:

```text
+-------------------+     +---------------------+     +-------------------+     +--------------------+
|  Data Collection  | --> |    Data Loading     | --> |   Data Cleaning   | --> |  Data Validation   |
|  (src/data_       |     |  & Integration      |     |  (src/data_       |     |  (src/data_        |
|   collection.py)  |     |  (src/data_         |     |   cleaning.py)    |     |   validation.py)   |
+-------------------+     |   integration.py)   |     +-------------------+     +--------------------+
                          +---------------------+                                          |
                                                                                           v
+-------------------+     +---------------------+     +-------------------+     +--------------------+
|    Streamlit      | <-- |   Unit Economics    | <-- |   Cloud Cost      | <-- |  Exploratory Data  |
|    Dashboard      |     |  (src/unit_         |     |   Analysis        |     |  Analysis (EDA)    |
|  (dashboard/      |     |   economics.py)     |     |  (src/cost_       |     |  (src/eda_         |
|   app.py)         |     +---------------------+     |   analysis.py)    |     |   analysis.py)     |
+-------------------+                                 +-------------------+     +--------------------+
```

```mermaid
flowchart LR
    A["1. Data Collection\n(data/raw/*.csv)"] --> B["2. Data Loading & Integration\n(unified_billing.parquet)"]
    B --> C["3. Data Cleaning\n(cleaned_billing.parquet)"]
    C --> D["4. Data Validation\n(data_quality_report.*)"]
    D --> E["5. Exploratory Data Analysis\n(eda_report.md + charts)"]
    E --> F["6. Cloud Cost Analysis\n(cost_analysis_report.md + tables)"]
    F --> G["7. Unit Economics\n(unit_economics_monthly.csv)"]
    G --> H["8. Streamlit Dashboard\n(dashboard/app.py)"]
```

### Stage-by-Stage Responsibilities
1. **Data Collection (`src/data_collection.py`):** Reads `config.yaml`, verifies accessibility of `aws_billing_sample.csv` and `azure_billing_sample.csv`, and validates required schema columns.
2. **Data Loading & Integration (`src/data_integration.py`):** Normalizes headers/aliases, preserves source lineage (`data_source`, `source_file`), enforces dtypes (`datetime64`, `float64`), combines both providers, and writes `unified_billing.csv` + Apache Arrow-backed `unified_billing.parquet`.
3. **Data Cleaning (`src/data_cleaning.py`):** Audits missing values, fills missing optional tags with `"unknown"`, quarantines missing/negative critical financial rows without fabricating costs, removes exact duplicates, enforces single currency (`USD`), and outputs `cleaned_billing.parquet` + `cleaning_summary.json`.
4. **Data Validation (`src/data_validation.py`):** Validates mandatory fields, ISO dates, numeric bounds, suspicious zero-cost/zero-usage patterns, allowed providers (`AWS`, `Azure`), currency consistency, and business-key uniqueness (`billing_date`, `cloud_provider`, `service_name`, `region`, `environment`).
5. **Exploratory Data Analysis (`src/eda_analysis.py`):** Computes descriptive statistics (`mean`, `median`, `min`, `max`), provider/service/region/monthly breakdowns, and generates Matplotlib PNG + Plotly HTML charts.
6. **Cloud Cost Analysis (`src/cost_analysis.py`):** Calculates separate AWS/Azure totals, Pareto cumulative service shares, month-over-month deltas, and flags unusual period-over-period shifts (`>= 25%`) for investigation.
7. **Unit Economics (`src/unit_economics.py`):** Validates `user_activity_sample.csv`, aligns periods (`2026-10` to `2026-12`), and computes `Cost per Premium User` and `Cost per Active User` using `safe_divide_metric()` to prevent division-by-zero errors.
8. **Interactive Dashboard (`dashboard/app.py`, `dashboard/data_loader.py`, `dashboard/charts.py`):** Presents KPIs, sidebar filters, 6 interactive Plotly visualizations, calculated insights, and summary tables.

---

## C. Technology Documentation

| Technology | Status in v1.0 | Actual Role in FinOpsFlow |
|---|---|---|
| **Python (3.13)** | Implemented | Core language powering all pipeline modules (`src/`), `main.py`, `dashboard/`, and `tests/`. |
| **Pandas** | Implemented | Tabular ingestion, schema alignment, cleaning, grouping, merging, and KPI aggregations. |
| **NumPy** | Implemented | Underlying numerical array operations supporting Pandas numeric validations and statistics. |
| **Apache Arrow (`pyarrow`)** | Implemented | Typed columnar interchange (`pa.Table.from_pandas`) and Parquet storage (`unified_billing.parquet`, `cleaned_billing.parquet`). |
| **Matplotlib** | Implemented | Static high-DPI PNG chart exports stored in `reports/figures/`. |
| **Plotly** | Implemented | Interactive HTML chart exports (`reports/interactive/`) and live dashboard charts (`dashboard/charts.py`). |
| **Streamlit** | Implemented | Interactive web dashboard (`dashboard/app.py`) and automated UI verification via `AppTest`. |
| **PyYAML (`yaml`)** | Implemented | Reads non-sensitive project paths, currency (`USD`), and provider rules from `config.yaml`. |
| **Pytest** | Implemented | Automated unit, integration, end-to-end pipeline, and Streamlit UI test suite (`tests/`). |
| **python-pptx** | Implemented | Generates the final project review PowerPoint deck (`reports/FinOpsFlow_Final_Presentation.pptx`). |
| **Git & GitHub** | Implemented | Version control and remote repository hosting (`https://github.com/mani948/FinOps`). |
| **SQL** | Planned (Not Implemented) | Included in `requirements.txt`/target architecture for future warehouse querying; not implemented in v1.0. |
| **PySpark** | Planned (Not Implemented) | Included in `requirements.txt` for future large-scale CUR processing; not implemented in v1.0. |

---

## D. Installation and Execution Guide

### 1. Clone the Repository
```bash
git clone https://github.com/mani948/FinOps.git FinOpsFlow
cd FinOpsFlow
```

### 2. Create and Activate a Virtual Environment (Windows PowerShell)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Run the End-to-End Data & Analytics Pipeline
```powershell
python main.py
```

### 5. Launch the Interactive Streamlit Dashboard
```powershell
streamlit run dashboard/app.py
```

### 6. Run the Automated Test Suite
```powershell
pytest -v
```

---

## E. Results and Limitations

### Implemented Features
- Complete 6-stage CLI analytical pipeline (`python main.py`) plus modular per-stage scripts (`python -m src.<module>`).
- Interactive Streamlit dashboard (`dashboard/app.py`) with 5 KPI cards, 4 dimension filters + Top-N slider, 6 interactive Plotly visualizations, calculated insights, and 3 data summary tabs.
- Comprehensive markdown and JSON reporting in `reports/` alongside static PNG and interactive HTML visualizations.

### Analytical Findings (Synthetic Sample Data Only)
- **Records Analyzed:** 36 valid billing records (`18` AWS, `18` Azure) from `2026-10-01` to `2026-12-11` (`USD`), with 0 missing values, 0 duplicates, and 0 invalid records.
- **Total Cloud Expenditure:** `$1,687.43` (`AWS: $922.03` / `54.64%`; `Azure: $765.40` / `45.36%`).
- **Highest-Cost Service:** `Amazon EC2` (`AWS`) at `$345.58` (`20.48%` of total spend), followed by `Virtual Machines` (`Azure`) at `$295.60` (`17.52%`).
- **Monthly Spend Progression:** `2026-10`: `$538.65` -> `2026-11`: `$558.62` (`+3.71%`) -> `2026-12`: `$590.16` (`+5.65%`).
- **Unit Economics (`Cost per Premium User`):**
  - `2026-10`: `$538.65 / 180` = **`$2.99`** (`$0.45` per active user)
  - `2026-11`: `$558.62 / 210` = **`$2.66`** (`$0.41` per active user)
  - `2026-12`: `$590.16 / 250` = **`$2.36`** (`$0.39` per active user)
  - 3-Month Blended Rate: `$1,687.43 / 640 premium user-months` = **`$2.64`**

### Limitations & Future Improvements
- **Synthetic Sample Data:** Billing and user activity CSVs are synthetic development samples (`36` billing rows, `3` monthly user-activity rows), not real AWS CUR or Azure Cost Management customer exports.
- **No Live Cloud API Integration:** No AWS/Azure credentials or live API connectors are implemented.
- **Short Historical Window:** Three monthly periods allow basic MoM comparisons, not seasonal forecasting or automated anomaly detection.
- **Platform-Wide User Attribution:** User counts are monthly totals without per-service or per-tenant resource tagging.
- **Single Currency (`USD`):** Multi-currency FX conversion is intentionally omitted until explicit exchange-rate tables are added.
- **Future Enhancements:** Add live AWS CUR / Azure Cost Management connectors, PySpark batch ingestion for multi-million-row CUR files, SQL analytics views (DuckDB/PostgreSQL), multi-currency FX tables, and automated unit-cost threshold alerts.
