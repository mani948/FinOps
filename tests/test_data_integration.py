"""Unit and integration tests for FinOpsFlow Day 3 data loading and integration."""

from pathlib import Path

import pandas as pd
import pytest

from src.data_integration import (
    UNIFIED_COLUMNS,
    integrate_billing_datasets,
    load_provider_datasets,
    read_unified_parquet_with_arrow,
    run_integration_pipeline,
    save_integrated_datasets,
    standardize_billing_dataset,
    standardize_column_names,
    validate_integrated_dataset,
)


def test_load_provider_datasets_returns_both() -> None:
    """Both AWS and Azure sample datasets should load as non-empty DataFrames."""
    aws_df, azure_df = load_provider_datasets()

    assert len(aws_df) == 18
    assert len(azure_df) == 18


def test_standardize_column_names_handles_aliases() -> None:
    """Mixed-case headers and known aliases should map to canonical names."""
    df = pd.DataFrame(
        {
            "Date": ["2026-10-01"],
            "Provider": ["AWS"],
            "Service": ["Amazon EC2"],
            "Quantity": [10],
            "Unit": ["Hours"],
            "Unblended Cost": [12.5],
            "Currency": ["USD"],
            "Location": ["us-east-1"],
        }
    )

    result = standardize_column_names(df)

    assert list(result.columns) == [
        "billing_date",
        "cloud_provider",
        "service_name",
        "usage_quantity",
        "usage_unit",
        "cost",
        "currency",
        "region",
    ]


def test_standardize_billing_dataset_fixes_inconsistent_types() -> None:
    """String numbers and date strings should convert to consistent dtypes."""
    raw_df = pd.DataFrame(
        {
            "billing_date": ["2026-10-01"],
            "cloud_provider": [" aws "],
            "service_name": [" Amazon EC2 "],
            "usage_quantity": ["720"],
            "usage_unit": [" Hours "],
            "cost": ["86.40"],
            "currency": [" USD "],
            "region": [" us-east-1 "],
            "data_source": ["synthetic_sample"],
        }
    )

    standardized = standardize_billing_dataset(
        raw_df, provider_name="AWS", source_file="aws_billing_sample.csv"
    )

    assert list(standardized.columns) == list(UNIFIED_COLUMNS)
    assert pd.api.types.is_datetime64_any_dtype(standardized["billing_date"])
    assert pd.api.types.is_float_dtype(standardized["usage_quantity"])
    assert pd.api.types.is_float_dtype(standardized["cost"])
    assert standardized.loc[0, "cloud_provider"] == "AWS"
    assert standardized.loc[0, "service_name"] == "Amazon EC2"
    assert standardized.loc[0, "source_file"] == "aws_billing_sample.csv"


def test_integrate_billing_datasets_combines_without_loss() -> None:
    """Combined DataFrame should retain exact AWS + Azure row counts and lineage."""
    aws_df, azure_df = load_provider_datasets()
    unified = integrate_billing_datasets(aws_df, azure_df)

    assert len(unified) == len(aws_df) + len(azure_df)
    assert list(unified.columns) == list(UNIFIED_COLUMNS)
    assert unified["cloud_provider"].value_counts().to_dict() == {
        "AWS": 18,
        "Azure": 18,
    }
    assert set(unified["source_file"].unique()) == {
        "aws_billing_sample.csv",
        "azure_billing_sample.csv",
    }
    assert set(unified["data_source"].unique()) == {"synthetic_sample"}


def test_validate_integrated_dataset_detects_row_mismatch() -> None:
    """Validation should fail if integrated row count does not match inputs."""
    aws_df, azure_df = load_provider_datasets()
    unified = integrate_billing_datasets(aws_df, azure_df)

    with pytest.raises(ValueError, match="Row count mismatch"):
        validate_integrated_dataset(
            unified.iloc[:-1], expected_aws_rows=18, expected_azure_rows=18
        )


def test_save_and_arrow_roundtrip(tmp_path: Path) -> None:
    """Unified dataset should save to CSV and Arrow Parquet with identical schema."""
    aws_df, azure_df = load_provider_datasets()
    unified = integrate_billing_datasets(aws_df, azure_df)

    saved_paths = save_integrated_datasets(unified, output_dir=tmp_path)

    assert saved_paths["csv"].is_file()
    assert saved_paths["parquet"].is_file()

    reloaded = read_unified_parquet_with_arrow(saved_paths["parquet"])
    assert len(reloaded) == len(unified)
    assert list(reloaded.columns) == list(unified.columns)
    assert pd.api.types.is_datetime64_any_dtype(reloaded["billing_date"])
    assert pd.api.types.is_float_dtype(reloaded["cost"])


def test_run_integration_pipeline_end_to_end(tmp_path: Path) -> None:
    """End-to-end integration pipeline should load, unify, validate, and save."""
    unified_df, saved_paths = run_integration_pipeline(output_dir=tmp_path)

    assert len(unified_df) == 36
    assert saved_paths["csv"].exists()
    assert saved_paths["parquet"].exists()
