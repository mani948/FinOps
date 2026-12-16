"""Unit and pipeline tests for FinOpsFlow Day 6 Exploratory Data Analysis."""

from pathlib import Path

import pandas as pd

from src.eda_analysis import (
    analyze_by_provider,
    analyze_by_region,
    analyze_by_service,
    analyze_monthly_trends,
    compute_descriptive_stats,
    load_validated_billing,
    run_eda_pipeline,
)


def test_load_validated_billing_returns_36_valid_rows() -> None:
    """Validated dataset loader should return 36 rows with billing_month derived."""
    df = load_validated_billing()

    assert len(df) == 36
    assert "billing_month" in df.columns
    assert set(df["cloud_provider"].unique()) == {"AWS", "Azure"}


def test_descriptive_stats_match_dataframe_totals() -> None:
    """Computed mean, median, min, max, and sum should match Pandas calculations."""
    df = load_validated_billing()
    stats = compute_descriptive_stats(df)

    overall = stats["overall"]
    assert overall["record_count"] == 36
    assert overall["total_cost"] == round(float(df["cost"].sum()), 2)
    assert overall["mean_cost"] == round(float(df["cost"].mean()), 2)
    assert overall["median_cost"] == round(float(df["cost"].median()), 2)
    assert overall["min_cost"] == round(float(df["cost"].min()), 2)
    assert overall["max_cost"] == round(float(df["cost"].max()), 2)
    assert set(stats["by_provider"].keys()) == {"AWS", "Azure"}


def test_provider_service_region_and_monthly_aggregations() -> None:
    """All EDA breakdown tables should preserve total expenditure."""
    df = load_validated_billing()
    expected_total = round(float(df["cost"].sum()), 2)

    provider_df = analyze_by_provider(df)
    assert len(provider_df) == 2
    assert round(float(provider_df["total_cost"].sum()), 2) == expected_total
    assert round(float(provider_df["cost_share_pct"].sum()), 1) == 100.0

    service_df = analyze_by_service(df)
    top_5_df = analyze_by_service(df, top_n=5)
    assert len(service_df) == 10
    assert len(top_5_df) == 5
    assert round(float(service_df["total_cost"].sum()), 2) == expected_total

    region_df = analyze_by_region(df)
    assert not region_df.empty
    assert round(float(region_df["total_cost"].sum()), 2) == expected_total

    monthly_df = analyze_monthly_trends(df)
    assert sorted(monthly_df["billing_month"].unique()) == [
        "2026-10",
        "2026-11",
        "2026-12",
    ]
    assert round(float(monthly_df["total_cost"].sum()), 2) == expected_total


def test_analyze_by_region_handles_missing_region_column() -> None:
    """Region breakdown should return an empty DataFrame if region is unavailable."""
    df = pd.DataFrame(
        {
            "cloud_provider": ["AWS"],
            "service_name": ["Amazon EC2"],
            "cost": [50.0],
        }
    )

    assert analyze_by_region(df).empty


def test_run_eda_pipeline_generates_charts_and_reports(tmp_path: Path) -> None:
    """End-to-end EDA pipeline should write PNGs, HTMLs, JSON, and Markdown."""
    results, saved_paths = run_eda_pipeline(output_dir=tmp_path, top_n=5)

    assert len(results["provider_df"]) == 2
    expected_keys = {
        "provider_comparison_png",
        "service_distribution_png",
        "monthly_trend_png",
        "top_services_png",
        "provider_comparison_html",
        "service_distribution_html",
        "monthly_trend_html",
        "top_services_html",
        "eda_summary_json",
        "eda_report_md",
    }
    assert set(saved_paths.keys()) == expected_keys
    for path in saved_paths.values():
        assert path.is_file()
        assert path.stat().st_size > 0
