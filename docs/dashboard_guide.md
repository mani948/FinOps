# FinOpsFlow Day 9 – Interactive Streamlit Dashboard Guide

## 1. Dashboard Structure

Located inside [`dashboard/`](../dashboard/):
- `dashboard/app.py` — Main Streamlit entry point (title, synthetic data banner, sidebar filters, 5 KPI cards, 6 Plotly charts, calculated business insights, and data summary tables).
- `dashboard/data_loader.py` — Thin orchestration layer that reuses `src/` modules (`data_collection.py`, `eda_analysis.py`, `cost_analysis.py`, `unit_economics.py`) to load data, apply filters, and compute KPIs and insights.
- `dashboard/charts.py` — Plotly figure builders with consistent provider colors, titles, axis labels, legends, and USD formatting.

## 2. How to Install Dependencies & Launch

From the project root (`C:\FinOpsFlow`):

```powershell
# 1. Create and activate virtual environment (optional if using Anaconda)
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Ensure processed datasets exist (already generated in data/processed/)
python -m src.data_integration
python -m src.data_cleaning

# 4. Launch the Streamlit dashboard
streamlit run dashboard/app.py
```

## 3. Known Limitations

- **Synthetic Sample Data:** Uses local synthetic sample files (`data/processed/cleaned_billing.parquet` and `data/raw/user_activity_sample.csv`), not live AWS Cost Explorer or Azure Cost Management APIs.
- **Period-Level User Attribution:** User counts in `user_activity_sample.csv` are platform-wide monthly totals (`user-months`), so filtering by a single cloud provider, service, or region compares that filtered cost against total platform premium users for the active periods.
- **Single Currency (`USD`):** Assumes all records share `USD`, enforced by the upstream cleaning and validation modules.
