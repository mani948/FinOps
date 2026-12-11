"""Data collection and validation helpers for FinOpsFlow billing datasets.

This module loads raw AWS and Microsoft Azure billing CSV files from the
configured ``data/raw/`` directory and runs basic schema and accessibility checks.
"""

from pathlib import Path
from typing import Dict, Optional, Tuple, Union

import pandas as pd
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"

REQUIRED_COLUMNS: Tuple[str, ...] = (
    "billing_date",
    "cloud_provider",
    "service_name",
    "usage_quantity",
    "usage_unit",
    "cost",
    "currency",
    "region",
)


def load_config(config_path: Union[str, Path] = DEFAULT_CONFIG_PATH) -> dict:
    """Load the project YAML configuration file."""
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}

    return config


def get_raw_data_dir(config_path: Union[str, Path] = DEFAULT_CONFIG_PATH) -> Path:
    """Resolve the raw data directory path from ``config.yaml``."""
    config = load_config(config_path)
    raw_relative = config.get("paths", {}).get("raw_data", "data/raw")
    raw_dir = Path(raw_relative)

    if not raw_dir.is_absolute():
        raw_dir = PROJECT_ROOT / raw_dir

    return raw_dir


def validate_billing_dataframe(
    df: pd.DataFrame,
    dataset_name: str,
    expected_provider: Optional[str] = None,
) -> None:
    """Verify that a loaded billing DataFrame is non-empty and has valid columns."""
    if df.empty:
        raise ValueError(f"{dataset_name} dataset is empty (0 rows).")

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"{dataset_name} dataset is missing required columns: {missing_columns}"
        )

    for numeric_col in ("usage_quantity", "cost"):
        if not pd.api.types.is_numeric_dtype(df[numeric_col]):
            raise ValueError(
                f"{dataset_name} column '{numeric_col}' must be numeric."
            )

    if expected_provider is not None:
        providers = set(df["cloud_provider"].dropna().astype(str).unique())
        if providers != {expected_provider}:
            raise ValueError(
                f"{dataset_name} expected cloud_provider '{expected_provider}', "
                f"found: {sorted(providers)}"
            )


def load_billing_csv(
    file_path: Union[str, Path],
    expected_provider: Optional[str] = None,
) -> pd.DataFrame:
    """Load a billing CSV file and validate its accessibility and schema."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Billing dataset not found: {path}")

    df = pd.read_csv(path)
    validate_billing_dataframe(
        df=df,
        dataset_name=path.name,
        expected_provider=expected_provider,
    )
    return df


def load_aws_billing(
    raw_dir: Optional[Union[str, Path]] = None,
    filename: str = "aws_billing_sample.csv",
) -> pd.DataFrame:
    """Load and validate the AWS sample billing dataset."""
    base_dir = Path(raw_dir) if raw_dir is not None else get_raw_data_dir()
    return load_billing_csv(base_dir / filename, expected_provider="AWS")


def load_azure_billing(
    raw_dir: Optional[Union[str, Path]] = None,
    filename: str = "azure_billing_sample.csv",
) -> pd.DataFrame:
    """Load and validate the Microsoft Azure sample billing dataset."""
    base_dir = Path(raw_dir) if raw_dir is not None else get_raw_data_dir()
    return load_billing_csv(base_dir / filename, expected_provider="Azure")


def load_all_billing_datasets(
    raw_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, pd.DataFrame]:
    """Load both AWS and Azure sample billing datasets into a dictionary."""
    return {
        "aws": load_aws_billing(raw_dir=raw_dir),
        "azure": load_azure_billing(raw_dir=raw_dir),
    }


if __name__ == "__main__":
    datasets = load_all_billing_datasets()
    for provider_key, billing_df in datasets.items():
        print(f"\n=== {provider_key.upper()} Sample Billing Dataset ===")
        print(f"Rows: {len(billing_df)} | Columns: {list(billing_df.columns)}")
        print(billing_df.head(3).to_string(index=False))
