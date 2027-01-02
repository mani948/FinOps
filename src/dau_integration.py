"""Daily Active Users (DAU) dataset ingestion, DuckDB processing, and validation.

Day 11 module for FinOpsFlow:
- Loads synthetic DAU data from ``data/raw/dau_sample.csv`` using DuckDB
- Validates dates, non-negative user counts, business units, missing values,
  and duplicate keys
- Aggregates DAU by ``(date, business_unit, environment)`` with DuckDB SQL
- Verifies join compatibility with ``data/processed/cleaned_billing.parquet``
- Writes processed outputs to ``data/processed/`` while keeping raw files intact
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.data_cleaning import inspect_missing_values
from src.data_collection import DEFAULT_CONFIG_PATH, get_raw_data_dir
from src.data_integration import get_processed_data_dir


DAU_REQUIRED_COLUMNS: Tuple[str, ...] = (
    "date",
    "business_unit",
    "daily_active_users",
)

ALLOWED_BUSINESS_UNITS: Tuple[str, ...] = (
    "core_platform",
    "release_qa",
    "platform_rnd",
)

BUSINESS_UNIT_TO_ENVIRONMENT: Dict[str, str] = {
    "core_platform": "production",
    "release_qa": "staging",
    "platform_rnd": "development",
}


@dataclass
class DAUValidationSummary:
    """Validation and quality summary for the Daily Active Users dataset."""

    original_row_count: int
    missing_values_total: int
    missing_values_by_column: Dict[str, int]
    invalid_date_records: int
    invalid_user_count_records: int
    invalid_business_unit_records: int
    duplicate_records: int
    valid_row_count: int
    distinct_dates: int
    business_units: List[str]
    user_categories: List[str]
    total_dau_sum: int
    billing_join_total_rows: Optional[int] = None
    billing_join_matched_rows: Optional[int] = None
    billing_join_coverage_pct: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)

    def format_report(self) -> str:
        """Format a concise human-readable validation report."""
        lines = [
            "=== FinOpsFlow DAU Validation Summary ===",
            f"Original row count           : {self.original_row_count}",
            f"Missing values (total)       : {self.missing_values_total}",
            f"Invalid date records         : {self.invalid_date_records}",
            f"Invalid user count records   : {self.invalid_user_count_records}",
            f"Invalid business unit records: {self.invalid_business_unit_records}",
            f"Duplicate records            : {self.duplicate_records}",
            f"Valid row count              : {self.valid_row_count}",
            f"Distinct dates               : {self.distinct_dates}",
            f"Business units               : {', '.join(self.business_units)}",
            f"User categories              : {', '.join(self.user_categories)}",
            f"Total DAU sum                : {self.total_dau_sum:,}",
        ]
        if self.billing_join_total_rows is not None:
            lines.append(
                f"Billing join coverage        : {self.billing_join_matched_rows}/"
                f"{self.billing_join_total_rows} ({self.billing_join_coverage_pct:.1f}%)"
            )
        return "\n".join(lines)


def load_dau_csv(
    raw_dir: Optional[Union[str, Path]] = None,
    filename: str = "dau_sample.csv",
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> pd.DataFrame:
    """Load the raw DAU CSV file via DuckDB without implicit type loss."""
    base_dir = (
        Path(raw_dir)
        if raw_dir is not None
        else get_raw_data_dir(config_path=config_path)
    )
    file_path = base_dir / filename
    if not file_path.is_file():
        raise FileNotFoundError(f"DAU dataset not found: {file_path}")

    con = duckdb.connect(database=":memory:")
    try:
        # Read all columns as strings first so validation detects bad dates/numbers explicitly.
        escaped_path = str(file_path).replace("'", "''")
        df = con.execute(
            f"SELECT * FROM read_csv('{escaped_path}', header=true, all_varchar=true)"
        ).df()
    finally:
        con.close()

    if df.empty:
        raise ValueError(f"DAU dataset is empty (0 rows): {file_path}")

    missing_cols = [col for col in DAU_REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"DAU dataset missing required columns: {missing_cols}"
        )

    return df


def validate_dau_dataframe(
    df: pd.DataFrame,
    allowed_business_units: Iterable[str] = ALLOWED_BUSINESS_UNITS,
) -> Tuple[pd.DataFrame, pd.DataFrame, DAUValidationSummary]:
    """Validate DAU dates, user counts, business units, missing values, and duplicates."""
    if df.empty:
        raise ValueError("Cannot validate an empty DAU DataFrame.")

    missing_cols = [col for col in DAU_REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"DAU DataFrame missing required columns: {missing_cols}")

    working = df.copy()
    original_count = len(working)
    missing_by_col = inspect_missing_values(working)
    missing_total = sum(missing_by_col.values())

    allowed_set = {str(bu).strip().lower() for bu in allowed_business_units}

    # 1. Validate dates strictly against YYYY-MM-DD
    date_text = working["date"].astype("string").str.strip()
    parsed_dates = pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
    invalid_date_mask = parsed_dates.isna()

    # 2. Validate daily_active_users: numeric, whole integer, non-negative (>= 0)
    dau_num = pd.to_numeric(working["daily_active_users"], errors="coerce")
    invalid_dau_mask = (
        dau_num.isna()
        | (dau_num < 0)
        | ((dau_num % 1) != 0)
    )

    # 3. Validate business_unit values
    bu_clean = working["business_unit"].astype("string").str.strip().str.lower()
    invalid_bu_mask = bu_clean.isna() | (~bu_clean.isin(allowed_set))

    invalid_mask = invalid_date_mask | invalid_dau_mask | invalid_bu_mask
    invalid_df = working.loc[invalid_mask].copy().reset_index(drop=True)
    valid_df = working.loc[~invalid_mask].copy()

    valid_df["date"] = parsed_dates.loc[~invalid_mask]
    valid_df["business_unit"] = bu_clean.loc[~invalid_mask].astype(str)
    valid_df["daily_active_users"] = dau_num.loc[~invalid_mask].astype("int64")

    if "user_category" not in valid_df.columns:
        valid_df["user_category"] = "unspecified"
    else:
        valid_df["user_category"] = (
            valid_df["user_category"]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
            .fillna("unspecified")
            .astype(str)
        )

    if "environment" not in valid_df.columns:
        valid_df["environment"] = (
            valid_df["business_unit"]
            .map(BUSINESS_UNIT_TO_ENVIRONMENT)
            .fillna("unknown")
        )
    else:
        env_series = (
            valid_df["environment"]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
        )
        valid_df["environment"] = env_series.fillna(
            valid_df["business_unit"].map(BUSINESS_UNIT_TO_ENVIRONMENT)
        ).fillna("unknown").astype(str)

    if "data_source" not in valid_df.columns:
        valid_df["data_source"] = "unknown"
    else:
        valid_df["data_source"] = (
            valid_df["data_source"]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
            .fillna("unknown")
            .astype(str)
        )

    # 4. Detect duplicate records on natural key (date, business_unit, user_category)
    key_cols = ["date", "business_unit", "user_category"]
    duplicate_mask = valid_df.duplicated(subset=key_cols, keep="first")
    duplicate_count = int(duplicate_mask.sum())
    valid_df = (
        valid_df.loc[~duplicate_mask]
        .sort_values(["date", "business_unit", "user_category"], kind="stable")
        .reset_index(drop=True)
    )

    ordered_cols = [
        "date",
        "business_unit",
        "environment",
        "user_category",
        "daily_active_users",
        "data_source",
    ]
    valid_df = valid_df.loc[:, ordered_cols]

    summary = DAUValidationSummary(
        original_row_count=original_count,
        missing_values_total=missing_total,
        missing_values_by_column=missing_by_col,
        invalid_date_records=int(invalid_date_mask.sum()),
        invalid_user_count_records=int(invalid_dau_mask.sum()),
        invalid_business_unit_records=int(invalid_bu_mask.sum()),
        duplicate_records=duplicate_count,
        valid_row_count=len(valid_df),
        distinct_dates=int(valid_df["date"].nunique()) if not valid_df.empty else 0,
        business_units=sorted(valid_df["business_unit"].unique().tolist()),
        user_categories=sorted(valid_df["user_category"].unique().tolist()),
        total_dau_sum=int(valid_df["daily_active_users"].sum()) if not valid_df.empty else 0,
    )
    return valid_df, invalid_df, summary


def aggregate_dau_with_duckdb(valid_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate validated DAU records by date and business unit using DuckDB SQL."""
    if valid_df.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "business_unit",
                "environment",
                "total_daily_active_users",
                "free_dau",
                "premium_dau",
                "internal_dau",
            ]
        )

    con = duckdb.connect(database=":memory:")
    try:
        con.register("dau_valid", valid_df)
        daily_df = con.execute(
            """
            SELECT
                CAST(date AS DATE) AS date,
                business_unit,
                environment,
                CAST(SUM(daily_active_users) AS BIGINT) AS total_daily_active_users,
                CAST(SUM(CASE WHEN LOWER(user_category) = 'free' THEN daily_active_users ELSE 0 END) AS BIGINT) AS free_dau,
                CAST(SUM(CASE WHEN LOWER(user_category) = 'premium' THEN daily_active_users ELSE 0 END) AS BIGINT) AS premium_dau,
                CAST(SUM(CASE WHEN LOWER(user_category) = 'internal' THEN daily_active_users ELSE 0 END) AS BIGINT) AS internal_dau
            FROM dau_valid
            GROUP BY CAST(date AS DATE), business_unit, environment
            ORDER BY date, business_unit
            """
        ).df()
    finally:
        con.close()

    daily_df["date"] = pd.to_datetime(daily_df["date"])
    return daily_df


def verify_billing_dau_join_with_duckdb(
    dau_daily_df: pd.DataFrame,
    billing_parquet_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Verify compatibility join between cleaned billing data and DAU via DuckDB."""
    billing_path = (
        Path(billing_parquet_path)
        if billing_parquet_path is not None
        else get_processed_data_dir() / "cleaned_billing.parquet"
    )
    if not billing_path.is_file():
        raise FileNotFoundError(
            f"Cleaned billing Parquet not found for join check: {billing_path}"
        )

    con = duckdb.connect(database=":memory:")
    try:
        con.register("dau_daily", dau_daily_df)
        escaped_billing = str(billing_path).replace("'", "''")
        joined_df = con.execute(
            f"""
            SELECT
                CAST(b.billing_date AS DATE) AS billing_date,
                b.cloud_provider,
                b.service_name,
                b.environment,
                d.business_unit,
                b.cost,
                d.total_daily_active_users,
                d.premium_dau
            FROM read_parquet('{escaped_billing}') AS b
            LEFT JOIN dau_daily AS d
              ON CAST(b.billing_date AS DATE) = CAST(d.date AS DATE)
             AND LOWER(b.environment) = LOWER(d.environment)
            ORDER BY billing_date, b.cloud_provider, b.service_name
            """
        ).df()
    finally:
        con.close()

    total_rows = int(len(joined_df))
    matched_rows = int(joined_df["total_daily_active_users"].notna().sum())
    unmatched_rows = total_rows - matched_rows
    coverage_pct = round((matched_rows / total_rows) * 100.0, 2) if total_rows > 0 else 0.0

    preview_df = joined_df.head(5).copy()
    preview_df["billing_date"] = pd.to_datetime(preview_df["billing_date"]).dt.strftime("%Y-%m-%d")

    return {
        "billing_total_rows": total_rows,
        "matched_billing_rows": matched_rows,
        "unmatched_billing_rows": unmatched_rows,
        "join_coverage_pct": coverage_pct,
        "sample_joined_records": preview_df.to_dict(orient="records"),
    }


def save_dau_outputs(
    valid_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    summary: DAUValidationSummary,
    processed_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Save validated DAU datasets (CSV + Arrow Parquet) and summary JSON."""
    target_dir = (
        Path(processed_dir)
        if processed_dir is not None
        else get_processed_data_dir()
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    dau_csv = target_dir / "dau_processed.csv"
    dau_parquet = target_dir / "dau_processed.parquet"
    daily_csv = target_dir / "dau_daily_by_business_unit.csv"
    daily_parquet = target_dir / "dau_daily_by_business_unit.parquet"
    summary_json = target_dir / "dau_validation_summary.json"

    valid_df.to_csv(dau_csv, index=False, date_format="%Y-%m-%d")
    pq.write_table(pa.Table.from_pandas(valid_df, preserve_index=False), dau_parquet)

    daily_df.to_csv(daily_csv, index=False, date_format="%Y-%m-%d")
    pq.write_table(pa.Table.from_pandas(daily_df, preserve_index=False), daily_parquet)

    with summary_json.open("w", encoding="utf-8") as file:
        json.dump(summary.to_dict(), file, indent=2)

    return {
        "dau_csv": dau_csv,
        "dau_parquet": dau_parquet,
        "dau_daily_csv": daily_csv,
        "dau_daily_parquet": daily_parquet,
        "dau_summary_json": summary_json,
    }


def run_dau_pipeline(
    raw_dir: Optional[Union[str, Path]] = None,
    processed_dir: Optional[Union[str, Path]] = None,
    billing_parquet_path: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Tuple[pd.DataFrame, pd.DataFrame, DAUValidationSummary, Dict[str, Any], Dict[str, Path]]:
    """Run the complete Day 11 DAU loading, DuckDB validation, and export flow."""
    raw_df = load_dau_csv(raw_dir=raw_dir, config_path=config_path)
    valid_df, _, summary = validate_dau_dataframe(raw_df)
    daily_df = aggregate_dau_with_duckdb(valid_df)

    join_check = verify_billing_dau_join_with_duckdb(
        daily_df, billing_parquet_path=billing_parquet_path
    )
    summary.billing_join_total_rows = join_check["billing_total_rows"]
    summary.billing_join_matched_rows = join_check["matched_billing_rows"]
    summary.billing_join_coverage_pct = join_check["join_coverage_pct"]

    saved_paths = save_dau_outputs(
        valid_df=valid_df,
        daily_df=daily_df,
        summary=summary,
        processed_dir=processed_dir,
    )
    return valid_df, daily_df, summary, join_check, saved_paths


if __name__ == "__main__":
    validated_dau, daily_bu_dau, dau_summary, join_info, outputs = run_dau_pipeline()
    print(dau_summary.format_report())
    print("\nSample validated DAU records (first 6 rows):")
    print(validated_dau.head(6).to_string(index=False))
    print("\nSample DuckDB billing + DAU join records (first 5 rows):")
    print(pd.DataFrame(join_info["sample_joined_records"]).to_string(index=False))
    print("\nSaved processed files:")
    for label, path in outputs.items():
        print(f"  - {label}: {path}")
