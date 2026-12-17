"""Unit and pipeline tests for FinOpsFlow Day 7 cloud cost analysis."""

from pathlib import Path

import pandas as pd
import pytest

from src.cost_analysis import (
    analyze_period_expenditure,
    calculate_provider_expenditure,
    calculate_service_contributions,
    calculate_total_expenditure,
    compare_providers,
    detect_unusual_cost_changes,
    identify_highest_cost_services,
    run_cost_analysis_pipeline,
)
from src.eda_analysis import load_validated_billing


def test_total_and_separate_provider_expenditures() -> None:
    """Total, AWS, and Azure expenditures should match exact validated sums."""
    df = load_validated_billing()

    total = calculate_total_expenditure(df)
    aws = calculate_provider_expenditure(df, "AWS")
    azure = calculate_provider_expenditure(df, "Azure")
    comparison = compare_providers(df)

    assert total == 1687.43
    assert aws["total_cost"] == 922.03
    assert aws["record_count"] == 18
    assert azure["total_cost"] == 765.40
    assert azure["record_count"] == 18
    assert round(aws["total_cost"] + azure["total_cost"], 2) == total
    assert comparison["aws_minus_azure_cost"] == 156.63


def test_service_contributions_and_top_services() -> None:
    """Service contributions should sum to 100% and identify top services."""
    df = load_validated_billing()
    service_df = calculate_service_contributions(df)
    top_services = identify_highest_cost_services(service_df, top_n=5)

    assert service_df["rank"].tolist() == list(range(1, 11))
    assert service_df["cumulative_share_pct"].iloc[-1] == 100.0
    assert len(top_services["top_overall"]) == 5
    assert top_services["top_overall"][0]["service_name"] == "Amazon EC2"
    assert top_services["top_by_provider"]["AWS"]["service_name"] == "Amazon EC2"
    assert top_services["top_by_provider"]["Azure"]["service_name"] == "Virtual Machines"


def test_period_expenditure_and_unusual_changes_on_real_sample() -> None:
    """Monthly breakdown should compute MoM changes and check threshold cleanly."""
    df = load_validated_billing()
    period_df = analyze_period_expenditure(df)
    changes = detect_unusual_cost_changes(df, threshold_pct=25.0)

    assert period_df["billing_month"].tolist() == ["2026-10", "2026-11", "2026-12"]
    assert round(float(period_df["total_cost"].sum()), 2) == 1687.43
    assert pd.isna(period_df.loc[0, "mom_change"])
    assert period_df.loc[1, "mom_change"] == 19.97
    assert changes["sufficient_history"] is True
    assert changes["flagged_changes"] == []


def test_detect_unusual_cost_changes_flags_spike_and_handles_short_history() -> None:
    """Spike detector should flag large MoM jumps and handle single-month input."""
    single_month_df = pd.DataFrame(
        {
            "billing_date": ["2026-10-01"],
            "cloud_provider": ["AWS"],
            "service_name": ["Amazon EC2"],
            "cost": [100.0],
            "currency": ["USD"],
        }
    )
    short_result = detect_unusual_cost_changes(single_month_df, min_periods=2)
    assert short_result["sufficient_history"] is False
    assert short_result["flagged_changes"] == []

    spike_df = pd.DataFrame(
        {
            "billing_date": ["2026-10-01", "2026-11-01"],
            "cloud_provider": ["AWS", "AWS"],
            "service_name": ["Amazon EC2", "Amazon EC2"],
            "cost": [100.0, 180.0],
            "currency": ["USD", "USD"],
        }
    )
    spike_result = detect_unusual_cost_changes(spike_df, threshold_pct=25.0)
    assert spike_result["sufficient_history"] is True
    assert len(spike_result["flagged_changes"]) == 1
    assert spike_result["flagged_changes"][0]["pct_change"] == 80.0


def test_mixed_currency_raises_value_error() -> None:
    """Cost aggregation must reject mixed currencies."""
    mixed_df = pd.DataFrame(
        {
            "billing_date": ["2026-10-01", "2026-10-02"],
            "cloud_provider": ["AWS", "Azure"],
            "service_name": ["Amazon EC2", "Virtual Machines"],
            "cost": [50.0, 40.0],
            "currency": ["USD", "EUR"],
        }
    )

    with pytest.raises(ValueError, match="Consistent single currency"):
        calculate_total_expenditure(mixed_df)


def test_run_cost_analysis_pipeline_saves_all_outputs(tmp_path: Path) -> None:
    """End-to-end Day 7 pipeline should export charts, CSV tables, JSON, and MD."""
    results, saved_paths = run_cost_analysis_pipeline(output_dir=tmp_path)

    assert results["total_cost"] == 1687.43
    expected_keys = {
        "pareto_png",
        "provider_monthly_png",
        "region_png",
        "pareto_html",
        "provider_monthly_html",
        "region_html",
        "provider_csv",
        "service_csv",
        "region_csv",
        "period_csv",
        "cost_analysis_json",
        "cost_analysis_report_md",
    }
    assert set(saved_paths.keys()) == expected_keys
    for path in saved_paths.values():
        assert path.is_file()
        assert path.stat().st_size > 0
