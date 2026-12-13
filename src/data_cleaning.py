"""Data cleaning and preprocessing module for FinOpsFlow.

Loads the integrated multi-cloud billing dataset from ``data/processed/``,
audits missing values, duplicates, data types, date formats, numerical bounds,
and currency consistency, and writes a validated cleaned dataset and summary
back to ``data/processed/``.
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.data_collection import DEFAULT_CONFIG_PATH, load_config
from src.data_integration import (
    UNIFIED_COLUMNS,
    get_processed_data_dir,
    read_unified_parquet_with_arrow,
)


CRITICAL_COLUMNS: Tuple[str, ...] = (
    "billing_date",
    "cloud_provider",
    "service_name",
    "usage_quantity",
    "cost",
    "currency",
)

OPTIONAL_TEXT_COLUMNS: Tuple[str, ...] = (
    "usage_unit",
    "region",
    "environment",
    "data_source",
    "source_file",
)

CRITICAL_TEXT_COLUMNS: Tuple[str, ...] = (
    "cloud_provider",
    "service_name",
    "currency",
)


@dataclass
class CleaningSummary:
    """Summary metrics recorded during data cleaning and preprocessing."""

    original_row_count: int
    missing_values_total: int
    missing_values_by_column: Dict[str, int]
    duplicate_records: int
    invalid_records: int
    final_cleaned_row_count: int
    currencies_found: List[str]
    currency_consistent: bool

    def to_dict(self) -> Dict[str, object]:
        """Convert summary dataclass to a JSON-serializable dictionary."""
        return asdict(self)

    def format_report(self) -> str:
        """Render a beginner-friendly human-readable cleaning summary."""
        lines = [
            "=== FinOpsFlow Data Cleaning Summary ===",
            f"Original row count      : {self.original_row_count}",
            f"Missing values (total)  : {self.missing_values_total}",
            f"Duplicate records       : {self.duplicate_records}",
            f"Invalid records         : {self.invalid_records}",
            f"Final cleaned row count : {self.final_cleaned_row_count}",
            f"Currencies found        : {', '.join(self.currencies_found) if self.currencies_found else 'None'}",
            f"Currency consistent     : {self.currency_consistent}",
        ]
        return "\n".join(lines)


def load_integrated_billing(
    input_path: Optional[Union[str, Path]] = None,
) -> pd.DataFrame:
    """Load the Day 3 unified billing dataset from Parquet or CSV."""
    if input_path is None:
        path = get_processed_data_dir() / "unified_billing.parquet"
    else:
        path = Path(input_path)

    if not path.is_file():
        raise FileNotFoundError(f"Integrated billing dataset not found: {path}")

    if path.suffix.lower() == ".parquet":
        return read_unified_parquet_with_arrow(path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)

    raise ValueError(f"Unsupported file format for cleaning: {path.suffix}")


def inspect_missing_values(df: pd.DataFrame) -> Dict[str, int]:
    """Count missing (NaN or blank string) values in every column."""
    missing_counts: Dict[str, int] = {}
    for col in df.columns:
        series = df[col]
        is_null = series.isna()
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            is_blank = series.fillna("").astype(str).str.strip().eq("")
            missing_counts[col] = int((is_null | is_blank).sum())
        else:
            missing_counts[col] = int(is_null.sum())
    return missing_counts


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Trim whitespace and convert blank strings to missing (NA)."""
    cleaned = series.astype("string").str.strip()
    return cleaned.mask(cleaned.eq(""), pd.NA)


def check_currency_consistency(
    df: pd.DataFrame,
    expected_currency: str = "USD",
) -> List[str]:
    """Ensure all non-missing currencies match a single expected currency.

    Different currencies are never combined or converted implicitly without
    an explicit, documented exchange rate table.
    """
    non_null_currencies = (
        df["currency"].dropna().astype(str).str.strip().str.upper().unique().tolist()
    )
    currencies = sorted(c for c in non_null_currencies if c)

    if len(currencies) > 1:
        raise ValueError(
            "Multiple currencies detected without an explicit conversion method "
            f"and documented exchange rate: {currencies}"
        )

    if currencies and currencies[0] != expected_currency.upper():
        raise ValueError(
            f"Currency mismatch: expected '{expected_currency.upper()}', "
            f"found '{currencies[0]}' with no documented exchange rate."
        )

    return currencies


def clean_billing_dataset(
    df: pd.DataFrame,
    expected_currency: str = "USD",
) -> Tuple[pd.DataFrame, pd.DataFrame, CleaningSummary]:
    """Clean, validate, and standardize an integrated billing DataFrame.

    Returns ``(cleaned_df, invalid_df, summary)`` so invalid records are
    surfaced explicitly rather than silently discarded or fabricated.
    """
    if df.empty:
        raise ValueError("Cannot clean an empty integrated billing dataset.")

    missing_columns = [col for col in CRITICAL_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Dataset is missing critical columns required for cleaning: {missing_columns}"
        )

    working_df = df.copy()
    original_row_count = len(working_df)
    missing_by_col = inspect_missing_values(working_df)
    missing_total = sum(missing_by_col.values())

    # Clean critical text columns without masking missing values.
    for col in CRITICAL_TEXT_COLUMNS:
        working_df[col] = _clean_text_series(working_df[col])

    # Normalize currency case before checking consistency.
    working_df["currency"] = working_df["currency"].str.upper()
    currencies_found = check_currency_consistency(
        working_df, expected_currency=expected_currency
    )

    # Fill missing optional metadata with explicit 'unknown' labels to avoid
    # dropping otherwise valid billing line items.
    for col in OPTIONAL_TEXT_COLUMNS:
        if col not in working_df.columns:
            working_df[col] = "unknown"
        else:
            working_df[col] = _clean_text_series(working_df[col]).fillna("unknown")

    # Standardize dates and validate numeric usage/cost columns.
    working_df["billing_date"] = pd.to_datetime(
        working_df["billing_date"], errors="coerce", format="mixed"
    )
    working_df["usage_quantity"] = pd.to_numeric(
        working_df["usage_quantity"], errors="coerce"
    ).astype("float64")
    working_df["cost"] = pd.to_numeric(
        working_df["cost"], errors="coerce"
    ).astype("float64")

    # Identify invalid rows: missing critical values or negative usage/cost.
    invalid_mask = pd.Series(False, index=working_df.index)
    for col in CRITICAL_COLUMNS:
        invalid_mask = invalid_mask | working_df[col].isna()

    invalid_mask = (
        invalid_mask
        | (working_df["usage_quantity"] < 0)
        | (working_df["cost"] < 0)
    )

    invalid_df = working_df.loc[invalid_mask].copy().reset_index(drop=True)
    valid_df = working_df.loc[~invalid_mask].copy()

    # Convert critical text columns to plain stripped strings now that NAs are separated.
    for col in (*CRITICAL_TEXT_COLUMNS, *OPTIONAL_TEXT_COLUMNS):
        valid_df[col] = valid_df[col].astype(str)

    # Identify and remove exact duplicate rows only.
    duplicate_mask = valid_df.duplicated(keep="first")
    duplicate_count = int(duplicate_mask.sum())
    cleaned_df = valid_df.loc[~duplicate_mask].copy()

    ordered_columns = [col for col in UNIFIED_COLUMNS if col in cleaned_df.columns]
    cleaned_df = (
        cleaned_df.loc[:, ordered_columns]
        .sort_values(
            by=["billing_date", "cloud_provider", "service_name"],
            kind="stable",
        )
        .reset_index(drop=True)
    )

    summary = CleaningSummary(
        original_row_count=original_row_count,
        missing_values_total=missing_total,
        missing_values_by_column=missing_by_col,
        duplicate_records=duplicate_count,
        invalid_records=len(invalid_df),
        final_cleaned_row_count=len(cleaned_df),
        currencies_found=currencies_found,
        currency_consistent=True,
    )
    return cleaned_df, invalid_df, summary


def save_cleaned_dataset(
    cleaned_df: pd.DataFrame,
    summary: CleaningSummary,
    output_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Save cleaned billing data (CSV + Arrow Parquet) and summary JSON."""
    target_dir = Path(output_dir) if output_dir is not None else get_processed_data_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    csv_path = target_dir / "cleaned_billing.csv"
    parquet_path = target_dir / "cleaned_billing.parquet"
    summary_path = target_dir / "cleaning_summary.json"

    cleaned_df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")
    arrow_table = pa.Table.from_pandas(cleaned_df, preserve_index=False)
    pq.write_table(arrow_table, parquet_path)

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(summary.to_dict(), file, indent=2)

    return {
        "csv": csv_path,
        "parquet": parquet_path,
        "summary": summary_path,
    }


def run_cleaning_pipeline(
    input_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Tuple[pd.DataFrame, pd.DataFrame, CleaningSummary, Dict[str, Path]]:
    """Run the full Day 4 cleaning pipeline and save cleaned outputs."""
    config = load_config(config_path)
    expected_currency = config.get("project", {}).get("currency", "USD")

    integrated_df = load_integrated_billing(input_path=input_path)
    cleaned_df, invalid_df, summary = clean_billing_dataset(
        integrated_df, expected_currency=expected_currency
    )
    saved_paths = save_cleaned_dataset(
        cleaned_df, summary, output_dir=output_dir
    )
    return cleaned_df, invalid_df, summary, saved_paths


if __name__ == "__main__":
    cleaned_data, invalid_data, cleaning_summary, output_paths = run_cleaning_pipeline()
    print(cleaning_summary.format_report())
    print("\nMissing values by column:")
    for column_name, count in cleaning_summary.missing_values_by_column.items():
        print(f"  - {column_name}: {count}")
    print("\nSaved cleaned outputs:")
    for label, file_path in output_paths.items():
        print(f"  - {label}: {file_path}")
