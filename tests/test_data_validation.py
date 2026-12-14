"""Unit and pipeline tests for FinOpsFlow Day 5 data validation rules."""

from pathlib import Path

import pandas as pd

from src.data_validation import (
    run_validation_pipeline,
    validate_billing_data,
)


def _valid_row(**overrides: object) -> dict:
    """Return a clean sample billing record with optional field overrides."""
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


def test_validate_real_cleaned_dataset(tmp_path: Path) -> None:
    """Day 4 cleaned dataset should pass all quality rules cleanly."""
    annotated_df, report, saved_paths = run_validation_pipeline(output_dir=tmp_path)

    assert report.total_records_checked == 36
    assert report.valid_records == 36
    assert report.invalid_records == 0
    assert report.suspicious_records_flagged == 0
    assert report.missing_values_total == 0
    assert report.duplicate_records == 0
    assert report.currencies_found == ["USD"]
    assert report.currency_consistent is True
    assert report.validation_issues == []
    assert len(annotated_df) == 36
    assert annotated_df["is_valid"].all()
    assert saved_paths["json"].is_file()
    assert saved_paths["markdown"].is_file()


def test_missing_required_columns_reported() -> None:
    """Missing required columns should be recorded without dropping data."""
    df = pd.DataFrame([{"billing_date": "2026-10-01", "cloud_provider": "AWS"}])

    annotated, report = validate_billing_data(df)

    assert report.total_records_checked == 1
    assert report.valid_records == 0
    assert report.invalid_records == 1
    assert "cost" in report.missing_required_columns
    assert report.validation_issues[0]["rule"] == "missing_required_columns"
    assert len(annotated) == 1


def test_invalid_date_and_missing_mandatory_value_flagged() -> None:
    """Bad date format and blank mandatory fields should be flagged as invalid."""
    df = pd.DataFrame(
        [
            _valid_row(billing_date="10/01/2026"),
            _valid_row(service_name="   ", region="eu-west-1"),
        ]
    )

    annotated, report = validate_billing_data(df)

    assert report.total_records_checked == 2
    assert report.invalid_records == 2
    assert report.valid_records == 0
    rules = {issue["rule"] for issue in report.validation_issues}
    assert "invalid_billing_date" in rules
    assert "missing_mandatory_value" in rules
    assert len(annotated) == 2


def test_negative_and_non_numeric_values_flagged_not_deleted() -> None:
    """Negative and non-numeric cost/usage values must be flagged and preserved."""
    df = pd.DataFrame(
        [
            _valid_row(cost=-15.0),
            _valid_row(service_name="Amazon S3", usage_quantity=-5.0),
            _valid_row(service_name="Amazon RDS", cost="bad_cost"),
        ]
    )

    annotated, report = validate_billing_data(df)

    assert report.total_records_checked == 3
    assert report.invalid_records == 3
    assert len(annotated) == 3
    assert not annotated["is_valid"].any()
    assert annotated["needs_review"].all()
    rules = {issue["rule"] for issue in report.validation_issues}
    assert {"negative_cost", "negative_usage", "non_numeric_cost"}.issubset(rules)


def test_suspicious_zero_patterns_flagged_for_review_without_deletion() -> None:
    """Zero-cost with usage and positive-cost with zero usage trigger review warnings."""
    df = pd.DataFrame(
        [
            _valid_row(cost=0.0, usage_quantity=100.0),
            _valid_row(service_name="Amazon S3", cost=25.0, usage_quantity=0.0),
        ]
    )

    annotated, report = validate_billing_data(df)

    assert report.total_records_checked == 2
    assert report.valid_records == 2
    assert report.invalid_records == 0
    assert report.suspicious_records_flagged == 2
    assert annotated["needs_review"].all()
    assert len(annotated) == 2
    rules = {issue["rule"] for issue in report.validation_issues}
    assert rules == {"zero_cost_positive_usage", "positive_cost_zero_usage"}


def test_invalid_provider_and_inconsistent_currency_flagged() -> None:
    """Unconfigured cloud providers and non-USD currencies should be flagged."""
    df = pd.DataFrame(
        [
            _valid_row(cloud_provider="GCP", currency="EUR"),
            _valid_row(service_name="Amazon S3", cloud_provider="AWS", currency="USD"),
        ]
    )

    _, report = validate_billing_data(
        df, allowed_providers=("AWS", "Azure"), expected_currency="USD"
    )

    assert report.invalid_records == 1
    assert report.valid_records == 1
    assert report.currencies_found == ["EUR", "USD"]
    assert report.currency_consistent is False
    rules = {issue["rule"] for issue in report.validation_issues}
    assert {"invalid_cloud_provider", "inconsistent_currency"}.issubset(rules)


def test_business_key_duplicates_detected() -> None:
    """Duplicate records sharing business keys should be flagged even if cost differs."""
    df = pd.DataFrame(
        [
            _valid_row(cost=86.40),
            _valid_row(cost=92.00),
            _valid_row(environment="staging", cost=28.80),
        ]
    )

    annotated, report = validate_billing_data(df)

    assert report.total_records_checked == 3
    assert report.duplicate_records == 1
    assert report.invalid_records == 2
    assert report.valid_records == 1
    assert len(annotated) == 3
    assert annotated["is_valid"].tolist() == [False, False, True]
