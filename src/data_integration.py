"""Data loading and integration module for FinOpsFlow.

Reuses Day 2 collection helpers to load AWS and Microsoft Azure billing
datasets separately, standardizes column names and data types, validates both
inputs, combines them into a unified DataFrame, and saves outputs in CSV and
Apache Arrow-backed Parquet formats inside ``data/processed/``.
"""

from pathlib import Path
from typing import Dict, Optional, Tuple, Union

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.data_collection import (
    DEFAULT_CONFIG_PATH,
    PROJECT_ROOT,
    load_aws_billing,
    load_azure_billing,
    load_config,
)


COLUMN_ALIASES: Dict[str, str] = {
    "date": "billing_date",
    "usage_date": "billing_date",
    "provider": "cloud_provider",
    "service": "service_name",
    "quantity": "usage_quantity",
    "unit": "usage_unit",
    "amount": "cost",
    "cost_usd": "cost",
    "unblended_cost": "cost",
    "location": "region",
}

UNIFIED_COLUMNS: Tuple[str, ...] = (
    "billing_date",
    "cloud_provider",
    "service_name",
    "usage_quantity",
    "usage_unit",
    "cost",
    "currency",
    "region",
    "environment",
    "data_source",
    "source_file",
)

STRING_COLUMNS: Tuple[str, ...] = (
    "cloud_provider",
    "service_name",
    "usage_unit",
    "currency",
    "region",
    "environment",
    "data_source",
    "source_file",
)


def get_processed_data_dir(
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Path:
    """Resolve the processed data directory path from ``config.yaml``."""
    config = load_config(config_path)
    processed_relative = config.get("paths", {}).get(
        "processed_data", "data/processed"
    )
    processed_dir = Path(processed_relative)

    if not processed_dir.is_absolute():
        processed_dir = PROJECT_ROOT / processed_dir

    return processed_dir


def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names to snake_case and apply known aliases."""
    standardized = df.copy()
    normalized_cols = []

    for col in standardized.columns:
        clean_col = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        normalized_cols.append(COLUMN_ALIASES.get(clean_col, clean_col))

    standardized.columns = normalized_cols
    return standardized


def standardize_billing_dataset(
    df: pd.DataFrame,
    provider_name: str,
    source_file: str,
) -> pd.DataFrame:
    """Standardize column names, provider label, source lineage, and dtypes."""
    if df.empty:
        raise ValueError(f"Cannot standardize empty {provider_name} dataset.")

    standardized = standardize_column_names(df)

    # Ensure cloud_provider and source lineage columns are consistently set.
    standardized["cloud_provider"] = provider_name
    if "environment" not in standardized.columns:
        standardized["environment"] = "unknown"
    if "data_source" not in standardized.columns:
        standardized["data_source"] = "unknown"
    standardized["source_file"] = source_file

    # Enforce consistent data types across both providers.
    standardized["billing_date"] = pd.to_datetime(
        standardized["billing_date"], errors="raise"
    )
    standardized["usage_quantity"] = pd.to_numeric(
        standardized["usage_quantity"], errors="raise"
    ).astype("float64")
    standardized["cost"] = pd.to_numeric(
        standardized["cost"], errors="raise"
    ).astype("float64")

    for col in STRING_COLUMNS:
        standardized[col] = (
            standardized[col].fillna("unknown").astype(str).str.strip()
        )

    return standardized.loc[:, list(UNIFIED_COLUMNS)]


def load_provider_datasets(
    raw_dir: Optional[Union[str, Path]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load AWS and Azure billing datasets separately and verify both loaded."""
    aws_df = load_aws_billing(raw_dir=raw_dir)
    azure_df = load_azure_billing(raw_dir=raw_dir)

    if aws_df.empty or azure_df.empty:
        raise ValueError(
            "Both AWS and Azure billing datasets must contain at least one row."
        )

    return aws_df, azure_df


def validate_integrated_dataset(
    df: pd.DataFrame,
    expected_aws_rows: int,
    expected_azure_rows: int,
) -> None:
    """Validate row counts, provider presence, schema, and column dtypes."""
    if df.empty:
        raise ValueError("Integrated billing dataset is empty.")

    missing_columns = [col for col in UNIFIED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Integrated dataset missing unified columns: {missing_columns}"
        )

    expected_total = expected_aws_rows + expected_azure_rows
    if len(df) != expected_total:
        raise ValueError(
            f"Row count mismatch after integration: expected {expected_total}, "
            f"got {len(df)}"
        )

    provider_counts = df["cloud_provider"].value_counts().to_dict()
    if provider_counts.get("AWS", 0) != expected_aws_rows:
        raise ValueError(
            f"AWS row count mismatch: expected {expected_aws_rows}, "
            f"got {provider_counts.get('AWS', 0)}"
        )
    if provider_counts.get("Azure", 0) != expected_azure_rows:
        raise ValueError(
            f"Azure row count mismatch: expected {expected_azure_rows}, "
            f"got {provider_counts.get('Azure', 0)}"
        )

    if not pd.api.types.is_datetime64_any_dtype(df["billing_date"]):
        raise TypeError("Column 'billing_date' must have a datetime64 dtype.")

    for numeric_col in ("usage_quantity", "cost"):
        if not pd.api.types.is_float_dtype(df[numeric_col]):
            raise TypeError(f"Column '{numeric_col}' must have a float64 dtype.")


def integrate_billing_datasets(
    aws_df: pd.DataFrame,
    azure_df: pd.DataFrame,
    aws_source_file: str = "aws_billing_sample.csv",
    azure_source_file: str = "azure_billing_sample.csv",
) -> pd.DataFrame:
    """Standardize and combine AWS and Azure billing DataFrames into one table."""
    aws_standardized = standardize_billing_dataset(
        aws_df, provider_name="AWS", source_file=aws_source_file
    )
    azure_standardized = standardize_billing_dataset(
        azure_df, provider_name="Azure", source_file=azure_source_file
    )

    unified_df = pd.concat(
        [aws_standardized, azure_standardized], ignore_index=True
    )
    unified_df = unified_df.sort_values(
        by=["billing_date", "cloud_provider", "service_name"],
        kind="stable",
    ).reset_index(drop=True)

    validate_integrated_dataset(
        unified_df,
        expected_aws_rows=len(aws_df),
        expected_azure_rows=len(azure_df),
    )
    return unified_df


def save_integrated_datasets(
    df: pd.DataFrame,
    output_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Save unified billing data as CSV and Apache Arrow-backed Parquet."""
    target_dir = Path(output_dir) if output_dir is not None else get_processed_data_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    csv_path = target_dir / "unified_billing.csv"
    parquet_path = target_dir / "unified_billing.parquet"

    df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")

    # Convert to an Apache Arrow Table for strongly typed columnar interchange.
    arrow_table = pa.Table.from_pandas(df, preserve_index=False)
    pq.write_table(arrow_table, parquet_path)

    return {"csv": csv_path, "parquet": parquet_path}


def read_unified_parquet_with_arrow(parquet_path: Union[str, Path]) -> pd.DataFrame:
    """Read the Arrow-backed Parquet file back into a Pandas DataFrame."""
    arrow_table = pq.read_table(parquet_path)
    return arrow_table.to_pandas()


def run_integration_pipeline(
    raw_dir: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
) -> Tuple[pd.DataFrame, Dict[str, Path]]:
    """Run the complete Day 3 loading, standardization, and integration flow."""
    aws_df, azure_df = load_provider_datasets(raw_dir=raw_dir)
    unified_df = integrate_billing_datasets(aws_df, azure_df)
    saved_paths = save_integrated_datasets(unified_df, output_dir=output_dir)
    return unified_df, saved_paths


if __name__ == "__main__":
    integrated_df, outputs = run_integration_pipeline()
    arrow_preview = pa.Table.from_pandas(integrated_df, preserve_index=False)

    print("=== FinOpsFlow Unified Billing Dataset ===")
    print(f"Total rows: {len(integrated_df)}")
    print("Rows by provider:")
    print(integrated_df["cloud_provider"].value_counts().to_string())
    print("\nDataFrame dtypes:")
    print(integrated_df.dtypes.to_string())
    print(f"\nApache Arrow Table memory (bytes): {arrow_preview.nbytes}")
    print(f"Saved CSV: {outputs['csv']}")
    print(f"Saved Parquet (Arrow): {outputs['parquet']}")
    print("\nSample integrated records (first 6 rows):")
    print(integrated_df.head(6).to_string(index=False))
