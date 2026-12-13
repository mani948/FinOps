"""Unit and pipeline tests for FinOpsFlow Day 4 data cleaning and preprocessing."""

from pathlib import Path

import pandas as pd
import pytest

from src.data_cleaning import (
    clean_billing_dataset,
    inspect_missing_values,
    run_cleaning_pipeline,
)


def _sample_row(**overrides: object) -> dict:
    """Create a valid sample integrated billing row with optional overrides."""
    row = {
        "billing_date": "2026-10-01",
        "cloud_provider": "AWS",
        "service_name": "Amazon EC2",
        "usage_quantity": 720.0,
        "usage_unit": "Hours",
        "cost": 86.40,
        "currency": "USD",
        "region": "us-east-1",
        "environment": "production",
        "data_source": "synthetic_sample",
        "source_file": "aws_billing_sample.csv",
    }
    row.update(overrides)
    return row


def test_clean_real_integrated_dataset(tmp_path: Path) -> None:
    """Running the pipeline on Day 3 unified data should validate all 36 rows."""
    cleaned_df, invalid_df, summary, saved_paths = run_cleaning_pipeline(
        output_dir=tmp_path
    )

    assert summary.original_row_count == 36
    assert summary.missing_values_total == 0
    assert summary.duplicate_records == 0
    assert summary.invalid_records == 0
    assert summary.final_cleaned_row_count == 36
    assert summary.currencies_found == ["USD"]
    assert summary.currency_consistent is True
    assert invalid_df.empty
    assert len(cleaned_df) == 36
    assert saved_paths["csv"].is_file()
    assert saved_paths["parquet"].is_file()
    assert saved_paths["summary"].is_file()


def test_optional_missing_metadata_preserved_with_unknown() -> None:
    """Missing optional tags should be filled with 'unknown' without dropping rows."""
    df = pd.DataFrame(
        [
            _sample_row(region=None, environment="  "),
            _sample_row(
                billing_date="2026-10-02",
                cloud_provider="Azure",
                service_name="Virtual Machines",
                cost=0.0,
                usage_quantity=0.0,
            ),
        ]
    )

    cleaned_df, invalid_df, summary = clean_billing_dataset(df)

    assert summary.original_row_count == 2
    assert summary.invalid_records == 0
    assert summary.final_cleaned_row_count == 2
    assert invalid_df.empty
    assert cleaned_df.loc[0, "region"] == "unknown"
    assert cleaned_df.loc[0, "environment"] == "unknown"


def test_missing_or_negative_cost_quarantined_not_imputed() -> None:
    """Rows with missing, non-numeric, or negative cost/usage must be flagged invalid."""
    df = pd.DataFrame(
        [
            _sample_row(),
            _sample_row(service_name="Amazon S3", cost=None),
            _sample_row(service_name="Amazon RDS", cost=-12.5),
            _sample_row(service_name="AWS Lambda", usage_quantity="not-a-number"),
            _sample_row(service_name="Amazon CloudFront", billing_date="invalid-date"),
        ]
    )

    cleaned_df, invalid_df, summary = clean_billing_dataset(df)

    assert summary.original_row_count == 5
    assert summary.invalid_records == 4
    assert summary.final_cleaned_row_count == 1
    assert len(invalid_df) == 4
    assert len(cleaned_df) == 1
    assert cleaned_df.loc[0, "service_name"] == "Amazon EC2"


def test_exact_duplicates_removed_while_distinct_rows_kept() -> None:
    """Exact duplicate rows should be deduplicated; distinct rows on same date stay."""
    df = pd.DataFrame(
        [
            _sample_row(environment="production", cost=86.40),
            _sample_row(environment="production", cost=86.40),
            _sample_row(environment="staging", cost=28.80),
        ]
    )

    cleaned_df, invalid_df, summary = clean_billing_dataset(df)

    assert summary.original_row_count == 3
    assert summary.duplicate_records == 1
    assert summary.invalid_records == 0
    assert summary.final_cleaned_row_count == 2
    assert invalid_df.empty


def test_mixed_currencies_raise_error() -> None:
    """Different currencies must never be combined without an explicit conversion."""
    df = pd.DataFrame(
        [
            _sample_row(currency="USD"),
            _sample_row(cloud_provider="Azure", service_name="Virtual Machines", currency="EUR"),
        ]
    )

    with pytest.raises(ValueError, match="Multiple currencies detected"):
        clean_billing_dataset(df, expected_currency="USD")


def test_inconsistent_dates_and_numeric_strings_standardized() -> None:
    """Mixed date formats and numeric strings should standardize cleanly."""
    df = pd.DataFrame(
        [
            _sample_row(billing_date="2026/10/01", usage_quantity="720", cost=" 86.40 "),
            _sample_row(
                billing_date="Oct 05, 2026",
                service_name="Amazon S3",
                usage_quantity="1500",
                cost="34.50",
            ),
        ]
    )

    cleaned_df, invalid_df, summary = clean_billing_dataset(df)

    assert summary.invalid_records == 0
    assert pd.api.types.is_datetime64_any_dtype(cleaned_df["billing_date"])
    assert pd.api.types.is_float_dtype(cleaned_df["cost"])
    assert cleaned_df["billing_date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2026-10-01",
        "2026-10-05",
    ]


def test_inspect_missing_values_counts_nan_and_blank_strings() -> None:
    """Missing value audit should count both NaNs and whitespace-only strings."""
    df = pd.DataFrame(
        [
            _sample_row(region=None, environment="   ", cost=None),
        ]
    )

    missing = inspect_missing_values(df)

    assert missing["region"] == 1
    assert missing["environment"] == 1
    assert missing["cost"] == 1
    assert missing["cloud_provider"] == 0
