"""Unit and integration tests for FinOpsFlow Day 11 DAU dataset integration."""

from pathlib import Path

import pandas as pd
import pytest

from src.dau_integration import (
    aggregate_dau_with_duckdb,
    load_dau_csv,
    run_dau_pipeline,
    validate_dau_dataframe,
    verify_billing_dau_join_with_duckdb,
)


def test_load_and_validate_dau_sample_success() -> None:
    """Synthetic DAU sample should load via DuckDB and pass all checks."""
    raw_df = load_dau_csv()
    valid_df, invalid_df, summary = validate_dau_dataframe(raw_df)

    assert summary.original_row_count == 61
    assert summary.valid_row_count == 61
    assert summary.missing_values_total == 0
    assert summary.invalid_date_records == 0
    assert summary.invalid_user_count_records == 0
    assert summary.invalid_business_unit_records == 0
    assert summary.duplicate_records == 0
    assert summary.distinct_dates == 32
    assert summary.business_units == ["core_platform", "platform_rnd", "release_qa"]
    assert summary.user_categories == ["Free", "Internal", "Premium"]
    assert invalid_df.empty
    assert len(valid_df) == 61


def test_validate_dau_catches_bad_dates_negative_counts_bad_bu_and_duplicates() -> None:
    """Validator should flag invalid rows and deduplicate natural key collisions."""
    df = pd.DataFrame(
        {
            "date": ["2026-10-01", "2026-10-01", "10/02/2026", "2026-10-05", "2026-10-07"],
            "business_unit": ["core_platform", "core_platform", "core_platform", "core_platform", "unknown_bu"],
            "user_category": ["Premium", "Premium", "Free", "Free", "Free"],
            "daily_active_users": ["155", "155", "500", "-10", "300"],
        }
    )

    valid_df, invalid_df, summary = validate_dau_dataframe(df)

    assert summary.original_row_count == 5
    assert summary.invalid_date_records == 1
    assert summary.invalid_user_count_records == 1
    assert summary.invalid_business_unit_records == 1
    assert summary.duplicate_records == 1
    assert summary.valid_row_count == 1
    assert len(invalid_df) == 3
    assert len(valid_df) == 1


def test_load_dau_csv_missing_file_raises(tmp_path: Path) -> None:
    """Missing DAU file should raise FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_dau_csv(raw_dir=tmp_path)


def test_duckdb_aggregation_and_billing_join_compatibility() -> None:
    """DuckDB aggregation and billing join should match 100% of billing rows."""
    raw_df = load_dau_csv()
    valid_df, _, _ = validate_dau_dataframe(raw_df)
    daily_df = aggregate_dau_with_duckdb(valid_df)

    assert len(daily_df) == 33
    assert (
        daily_df["free_dau"] + daily_df["premium_dau"] + daily_df["internal_dau"]
        == daily_df["total_daily_active_users"]
    ).all()

    join_result = verify_billing_dau_join_with_duckdb(daily_df)
    assert join_result["billing_total_rows"] == 36
    assert join_result["matched_billing_rows"] == 36
    assert join_result["unmatched_billing_rows"] == 0
    assert join_result["join_coverage_pct"] == 100.0


def test_run_dau_pipeline_saves_processed_outputs(tmp_path: Path) -> None:
    """End-to-end Day 11 pipeline should export Parquet, CSV, and JSON summary."""
    valid_df, daily_df, summary, join_info, saved_paths = run_dau_pipeline(
        processed_dir=tmp_path
    )

    assert len(valid_df) == 61
    assert len(daily_df) == 33
    assert summary.billing_join_coverage_pct == 100.0
    assert join_info["matched_billing_rows"] == 36
    expected_keys = {
        "dau_csv",
        "dau_parquet",
        "dau_daily_csv",
        "dau_daily_parquet",
        "dau_summary_json",
    }
    assert set(saved_paths.keys()) == expected_keys
    for path in saved_paths.values():
        assert path.is_file()
        assert path.stat().st_size > 0
