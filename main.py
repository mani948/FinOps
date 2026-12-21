"""End-to-end pipeline runner for FinOpsFlow.

Connects all analytical stages in sequence:
1. Multi-cloud data integration (AWS + Azure)
2. Data cleaning and preprocessing
3. Data validation and quality reporting
4. Exploratory Data Analysis (EDA)
5. Cloud cost analysis
6. Unit economics and Cost per Premium User

Run from the project root:
    python main.py
"""

from pathlib import Path
from typing import Any, Dict, Optional, Union

from src.cost_analysis import run_cost_analysis_pipeline
from src.data_cleaning import run_cleaning_pipeline
from src.data_collection import DEFAULT_CONFIG_PATH
from src.data_integration import run_integration_pipeline
from src.data_validation import run_validation_pipeline
from src.eda_analysis import run_eda_pipeline
from src.unit_economics import run_unit_economics_pipeline


def run_full_pipeline(
    raw_dir: Optional[Union[str, Path]] = None,
    processed_dir: Optional[Union[str, Path]] = None,
    reports_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Dict[str, Any]:
    """Execute the complete FinOpsFlow data and analytics pipeline."""
    unified_df, integration_paths = run_integration_pipeline(
        raw_dir=raw_dir,
        output_dir=processed_dir,
    )

    cleaned_df, _, cleaning_summary, cleaning_paths = run_cleaning_pipeline(
        input_path=integration_paths["parquet"],
        output_dir=processed_dir,
        config_path=config_path,
    )

    _, quality_report, validation_paths = run_validation_pipeline(
        input_path=cleaning_paths["parquet"],
        output_dir=reports_dir,
        config_path=config_path,
    )

    eda_results, eda_paths = run_eda_pipeline(
        input_path=cleaning_paths["parquet"],
        output_dir=reports_dir,
        config_path=config_path,
    )

    cost_results, cost_paths = run_cost_analysis_pipeline(
        input_path=cleaning_paths["parquet"],
        output_dir=reports_dir,
        config_path=config_path,
    )

    unit_df, unit_summary, unit_paths = run_unit_economics_pipeline(
        billing_input_path=cleaning_paths["parquet"],
        user_raw_dir=raw_dir,
        reports_output_dir=reports_dir,
        processed_output_dir=processed_dir,
        config_path=config_path,
    )

    return {
        "unified_rows": len(unified_df),
        "cleaned_rows": len(cleaned_df),
        "cleaning_summary": cleaning_summary,
        "quality_report": quality_report,
        "eda_results": eda_results,
        "cost_results": cost_results,
        "unit_df": unit_df,
        "unit_summary": unit_summary,
        "saved_paths": {
            **integration_paths,
            **cleaning_paths,
            **validation_paths,
            **eda_paths,
            **cost_paths,
            **unit_paths,
        },
    }


if __name__ == "__main__":
    summary = run_full_pipeline()
    print("=== FinOpsFlow Complete Pipeline Execution (Synthetic Sample Data) ===")
    print(f"Unified records integrated : {summary['unified_rows']}")
    print(f"Cleaned records retained   : {summary['cleaned_rows']}")
    print(
        f"Validated valid records    : {summary['quality_report'].valid_records} / "
        f"{summary['quality_report'].total_records_checked}"
    )
    print(
        f"Total Cloud Expenditure    : ${summary['cost_results']['total_cost']:,.2f} "
        f"({summary['cost_results']['currency']})"
    )
    print(
        f"AWS / Azure Spend          : ${summary['cost_results']['comparison']['aws']['total_cost']:,.2f} / "
        f"${summary['cost_results']['comparison']['azure']['total_cost']:,.2f}"
    )
    print(
        f"Cost per Premium User-Mo.  : ${summary['unit_summary']['overall_cost_per_premium_user_month']:,.2f}"
    )
    print("\nPipeline completed. Launch the interactive dashboard with:")
    print("    streamlit run dashboard/app.py")
