"""Unit tests for the FinOpsFlow Day 2 billing data collection module."""

from pathlib import Path

import pandas as pd
import pytest

from src.data_collection import (
    REQUIRED_COLUMNS,
    load_all_billing_datasets,
    load_aws_billing,
    load_azure_billing,
    load_billing_csv,
)


def test_load_aws_billing_success() -> None:
    """AWS sample dataset should load with all required columns and numeric metrics."""
    df = load_aws_billing()

    assert not df.empty
    assert set(REQUIRED_COLUMNS).issubset(df.columns)
    assert set(df["cloud_provider"].unique()) == {"AWS"}
    assert pd.api.types.is_numeric_dtype(df["usage_quantity"])
    assert pd.api.types.is_numeric_dtype(df["cost"])


def test_load_azure_billing_success() -> None:
    """Azure sample dataset should load with all required columns and numeric metrics."""
    df = load_azure_billing()

    assert not df.empty
    assert set(REQUIRED_COLUMNS).issubset(df.columns)
    assert set(df["cloud_provider"].unique()) == {"Azure"}
    assert pd.api.types.is_numeric_dtype(df["usage_quantity"])
    assert pd.api.types.is_numeric_dtype(df["cost"])


def test_load_all_billing_datasets_returns_both_providers() -> None:
    """Combined loader should return both 'aws' and 'azure' DataFrames."""
    datasets = load_all_billing_datasets()

    assert set(datasets.keys()) == {"aws", "azure"}
    assert len(datasets["aws"]) > 0
    assert len(datasets["azure"]) > 0


def test_load_billing_csv_missing_file_raises(tmp_path: Path) -> None:
    """Missing CSV file should raise FileNotFoundError."""
    missing_file = tmp_path / "does_not_exist.csv"

    with pytest.raises(FileNotFoundError):
        load_billing_csv(missing_file)


def test_load_billing_csv_missing_column_raises(tmp_path: Path) -> None:
    """CSV missing any required column should raise ValueError."""
    bad_csv = tmp_path / "bad_billing.csv"
    bad_csv.write_text(
        "billing_date,cloud_provider,service_name\n2026-10-01,AWS,Amazon EC2\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="missing required columns"):
        load_billing_csv(bad_csv)


def test_load_billing_csv_empty_rows_raises(tmp_path: Path) -> None:
    """CSV with headers only (0 rows) should raise ValueError."""
    empty_csv = tmp_path / "empty_billing.csv"
    empty_csv.write_text(",".join(REQUIRED_COLUMNS) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="empty"):
        load_billing_csv(empty_csv)


def test_load_billing_csv_wrong_provider_raises(tmp_path: Path) -> None:
    """CSV with unexpected cloud_provider should raise ValueError."""
    wrong_provider_csv = tmp_path / "wrong_provider.csv"
    wrong_provider_csv.write_text(
        "billing_date,cloud_provider,service_name,usage_quantity,usage_unit,cost,currency,region\n"
        "2026-10-01,Azure,Virtual Machines,10,Hours,5.0,USD,eastus\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="expected cloud_provider"):
        load_billing_csv(wrong_provider_csv, expected_provider="AWS")
