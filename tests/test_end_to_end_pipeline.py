"""End-to-end integration test covering the complete FinOpsFlow pipeline."""

from pathlib import Path
import shutil

from main import run_full_pipeline
from src.data_collection import get_raw_data_dir


def test_full_pipeline_executes_end_to_end(tmp_path: Path) -> None:
    """Running main.run_full_pipeline should connect all modules cleanly."""
    raw_copy_dir = tmp_path / "raw"
    raw_copy_dir.mkdir(parents=True, exist_ok=True)
    source_raw_dir = get_raw_data_dir()

    for filename in (
        "aws_billing_sample.csv",
        "azure_billing_sample.csv",
        "user_activity_sample.csv",
    ):
        shutil.copy2(source_raw_dir / filename, raw_copy_dir / filename)

    processed_dir = tmp_path / "processed"
    reports_dir = tmp_path / "reports"

    result = run_full_pipeline(
        raw_dir=raw_copy_dir,
        processed_dir=processed_dir,
        reports_dir=reports_dir,
    )

    assert result["unified_rows"] == 36
    assert result["cleaned_rows"] == 36
    assert result["quality_report"].valid_records == 36
    assert result["quality_report"].invalid_records == 0
    assert result["cost_results"]["total_cost"] == 1687.43
    assert result["unit_summary"]["total_premium_user_months"] == 640
    assert result["unit_summary"]["overall_cost_per_premium_user_month"] == 2.64
    assert (processed_dir / "cleaned_billing.parquet").is_file()
    assert (processed_dir / "unit_economics_monthly.csv").is_file()
    assert (reports_dir / "data_quality_report.md").is_file()
    assert (reports_dir / "eda_report.md").is_file()
    assert (reports_dir / "cost_analysis_report.md").is_file()
    assert (reports_dir / "unit_economics_report.md").is_file()
