"""Unit and pipeline tests for FinOpsFlow Day 8 unit economics."""

from pathlib import Path

import pandas as pd
import pytest

from src.cost_analysis import analyze_period_expenditure
from src.eda_analysis import load_validated_billing
from src.unit_economics import (
    calculate_unit_economics,
    combine_cost_and_user_activity,
    load_user_activity,
    run_unit_economics_pipeline,
    safe_divide_metric,
    validate_user_activity,
)


def test_safe_divide_metric_handles_zero_and_missing() -> None:
    """Safe division should return None for zero, negative, or missing denominators."""
    assert safe_divide_metric(500.0, 100.0) == 5.0
    assert safe_divide_metric(500.0, 0) is None
    assert safe_divide_metric(500.0, -5) is None
    assert safe_divide_metric(500.0, None) is None
    assert safe_divide_metric(500.0, float("nan")) is None
    assert safe_divide_metric(None, 100.0) is None


def test_load_and_validate_user_activity_sample() -> None:
    """Synthetic user activity sample should load and validate across 3 months."""
    raw_df = load_user_activity()
    validated = validate_user_activity(raw_df)

    assert len(validated) == 3
    assert validated["billing_period"].tolist() == ["2026-10", "2026-11", "2026-12"]
    assert validated["premium_users"].tolist() == [180.0, 210.0, 250.0]


def test_unit_economics_calculations_on_sample_data() -> None:
    """Cost per Premium User and Cost per Active User should match exact formulas."""
    billing_df = load_validated_billing()
    period_cost_df = analyze_period_expenditure(billing_df)
    user_df = validate_user_activity(load_user_activity())

    merged_df, alignment = combine_cost_and_user_activity(period_cost_df, user_df)
    unit_df = calculate_unit_economics(merged_df)

    assert alignment["matched_periods"] == ["2026-10", "2026-11", "2026-12"]
    assert unit_df["cost_per_premium_user"].tolist() == [2.99, 2.66, 2.36]
    assert unit_df["cost_per_active_user"].tolist() == [0.45, 0.41, 0.39]
    assert (unit_df["unit_economics_status"] == "valid").all()


def test_zero_and_missing_premium_users_handled_without_division_error() -> None:
    """Zero or missing premium_users should yield NaN and explicit status."""
    period_cost_df = pd.DataFrame(
        {
            "billing_month": ["2026-10", "2026-11"],
            "total_cost": [500.0, 600.0],
        }
    )
    user_df = validate_user_activity(
        pd.DataFrame(
            {
                "billing_period": ["2026-10", "2026-11"],
                "total_active_users": [1000, 0],
                "premium_users": [0, None],
            }
        )
    )

    merged_df, _ = combine_cost_and_user_activity(period_cost_df, user_df)
    unit_df = calculate_unit_economics(merged_df)

    assert pd.isna(unit_df.loc[0, "cost_per_premium_user"])
    assert unit_df.loc[0, "cost_per_active_user"] == 0.5
    assert unit_df.loc[0, "unit_economics_status"] == "missing_or_zero_premium_users"

    assert pd.isna(unit_df.loc[1, "cost_per_premium_user"])
    assert pd.isna(unit_df.loc[1, "cost_per_active_user"])
    assert unit_df.loc[1, "unit_economics_status"] == "missing_or_zero_premium_users"


def test_user_activity_validation_rejects_invalid_cases() -> None:
    """Negative counts, duplicate periods, and premium > active should raise."""
    with pytest.raises(ValueError, match="negative"):
        validate_user_activity(
            pd.DataFrame(
                {
                    "billing_period": ["2026-10"],
                    "total_active_users": [100],
                    "premium_users": [-5],
                }
            )
        )

    with pytest.raises(ValueError, match="exceed total_active_users"):
        validate_user_activity(
            pd.DataFrame(
                {
                    "billing_period": ["2026-10"],
                    "total_active_users": [100],
                    "premium_users": [150],
                }
            )
        )

    with pytest.raises(ValueError, match="Duplicate billing_period"):
        validate_user_activity(
            pd.DataFrame(
                {
                    "billing_period": ["2026-10", "2026-10"],
                    "total_active_users": [100, 120],
                    "premium_users": [20, 25],
                }
            )
        )


def test_unmatched_periods_raise_value_error() -> None:
    """Disjoint billing and user activity periods should fail clearly."""
    cost_df = pd.DataFrame({"billing_month": ["2026-10"], "total_cost": [500.0]})
    user_df = validate_user_activity(
        pd.DataFrame(
            {
                "billing_period": ["2026-12"],
                "total_active_users": [1000],
                "premium_users": [100],
            }
        )
    )

    with pytest.raises(ValueError, match="No overlapping billing periods"):
        combine_cost_and_user_activity(cost_df, user_df)


def test_run_unit_economics_pipeline_saves_all_outputs(tmp_path: Path) -> None:
    """End-to-end Day 8 pipeline should write charts, CSVs, JSON, and report."""
    reports_dir = tmp_path / "reports"
    processed_dir = tmp_path / "processed"

    unit_df, summary, saved_paths = run_unit_economics_pipeline(
        reports_output_dir=reports_dir,
        processed_output_dir=processed_dir,
    )

    assert len(unit_df) == 3
    assert summary["total_cloud_cost"] == 1687.43
    assert summary["overall_cost_per_premium_user_month"] == 2.64
    expected_keys = {
        "cost_vs_users_png",
        "cost_per_premium_png",
        "cost_per_active_png",
        "cost_vs_users_html",
        "cost_per_premium_html",
        "cost_per_active_html",
        "processed_unit_economics_csv",
        "report_table_csv",
        "unit_economics_json",
        "unit_economics_report_md",
    }
    assert set(saved_paths.keys()) == expected_keys
    for path in saved_paths.values():
        assert path.is_file()
        assert path.stat().st_size > 0
