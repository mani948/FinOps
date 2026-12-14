"""Data validation and quality check module for FinOpsFlow.

Reuses the Day 4 cleaned dataset (``data/processed/cleaned_billing.parquet``)
and project configuration to run schema, completeness, date, numeric, provider,
currency, and business-key duplicate checks without modifying raw data or
silently deleting suspicious records.
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

import pandas as pd

from src.data_cleaning import inspect_missing_values
from src.data_collection import (
    DEFAULT_CONFIG_PATH,
    PROJECT_ROOT,
    REQUIRED_COLUMNS,
    load_config,
)
from src.data_integration import (
    get_processed_data_dir,
    read_unified_parquet_with_arrow,
)


BUSINESS_KEY_COLUMNS: Tuple[str, ...] = (
    "billing_date",
    "cloud_provider",
    "service_name",
    "region",
    "environment",
)

ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass
class DataQualityReport:
    """Structured summary of data quality and validation findings."""

    dataset_name: str
    total_records_checked: int
    valid_records: int
    invalid_records: int
    suspicious_records_flagged: int
    missing_values_total: int
    missing_values_by_column: Dict[str, int]
    duplicate_records: int
    currencies_found: List[str]
    currency_consistent: bool
    missing_required_columns: List[str]
    validation_issues: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable representation of the report."""
        return asdict(self)

    def format_text(self) -> str:
        """Render a concise, human-readable data quality summary."""
        lines = [
            "=== FinOpsFlow Data Quality Report ===",
            f"Dataset                   : {self.dataset_name}",
            f"Total records checked     : {self.total_records_checked}",
            f"Valid records             : {self.valid_records}",
            f"Invalid records           : {self.invalid_records}",
            f"Suspicious records flagged: {self.suspicious_records_flagged}",
            f"Missing values (total)    : {self.missing_values_total}",
            f"Duplicate records         : {self.duplicate_records}",
            f"Currencies found          : {', '.join(self.currencies_found) if self.currencies_found else 'None'}",
            f"Currency consistent       : {self.currency_consistent}",
            f"Validation issues count   : {len(self.validation_issues)}",
        ]
        return "\n".join(lines)


def get_reports_dir(
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Path:
    """Resolve the reports directory path from ``config.yaml``."""
    config = load_config(config_path)
    reports_relative = config.get("paths", {}).get("reports", "reports")
    reports_dir = Path(reports_relative)

    if not reports_dir.is_absolute():
        reports_dir = PROJECT_ROOT / reports_dir

    return reports_dir


def load_cleaned_billing(
    input_path: Optional[Union[str, Path]] = None,
) -> Tuple[pd.DataFrame, Path]:
    """Load the Day 4 cleaned billing dataset from Parquet or CSV."""
    if input_path is None:
        path = get_processed_data_dir() / "cleaned_billing.parquet"
    else:
        path = Path(input_path)

    if not path.is_file():
        raise FileNotFoundError(f"Cleaned billing dataset not found: {path}")

    if path.suffix.lower() == ".parquet":
        return read_unified_parquet_with_arrow(path), path
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path), path

    raise ValueError(f"Unsupported cleaned dataset format: {path.suffix}")


def validate_required_columns(
    df: pd.DataFrame,
    required_columns: Iterable[str] = REQUIRED_COLUMNS,
) -> List[str]:
    """Return a list of any required columns missing from the DataFrame."""
    return [col for col in required_columns if col not in df.columns]


def check_billing_dates(df: pd.DataFrame) -> pd.Series:
    """Return a boolean mask where ``billing_date`` is missing or invalid."""
    if "billing_date" not in df.columns:
        return pd.Series(True, index=df.index)

    series = df["billing_date"]
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.isna()

    text_dates = series.astype("string").str.strip()
    matches_iso = text_dates.fillna("").str.match(ISO_DATE_PATTERN)
    parsed = pd.to_datetime(text_dates, format="%Y-%m-%d", errors="coerce")
    return (~matches_iso) | parsed.isna()


def check_numeric_and_value_bounds(df: pd.DataFrame) -> Dict[str, pd.Series]:
    """Evaluate numeric validity, negative values, and suspicious zero patterns."""
    usage_num = (
        pd.to_numeric(df["usage_quantity"], errors="coerce")
        if "usage_quantity" in df.columns
        else pd.Series(float("nan"), index=df.index)
    )
    cost_num = (
        pd.to_numeric(df["cost"], errors="coerce")
        if "cost" in df.columns
        else pd.Series(float("nan"), index=df.index)
    )

    usage_missing = (
        df["usage_quantity"].isna()
        if "usage_quantity" in df.columns
        else pd.Series(True, index=df.index)
    )
    cost_missing = (
        df["cost"].isna()
        if "cost" in df.columns
        else pd.Series(True, index=df.index)
    )

    non_numeric_usage = (~usage_missing) & usage_num.isna()
    non_numeric_cost = (~cost_missing) & cost_num.isna()
    negative_usage = usage_num.notna() & (usage_num < 0)
    negative_cost = cost_num.notna() & (cost_num < 0)

    # Suspicious patterns are flagged for review without removing rows.
    zero_cost_positive_usage = (
        cost_num.notna() & usage_num.notna() & (cost_num == 0) & (usage_num > 0)
    )
    positive_cost_zero_usage = (
        cost_num.notna() & usage_num.notna() & (cost_num > 0) & (usage_num == 0)
    )

    return {
        "non_numeric_usage": non_numeric_usage,
        "non_numeric_cost": non_numeric_cost,
        "negative_usage": negative_usage,
        "negative_cost": negative_cost,
        "zero_cost_positive_usage": zero_cost_positive_usage,
        "positive_cost_zero_usage": positive_cost_zero_usage,
    }


def check_cloud_providers(
    df: pd.DataFrame,
    allowed_providers: Iterable[str] = ("AWS", "Azure"),
) -> pd.Series:
    """Return a boolean mask where ``cloud_provider`` is not in allowed providers."""
    if "cloud_provider" not in df.columns:
        return pd.Series(True, index=df.index)

    allowed_set = {str(p).strip() for p in allowed_providers}
    values = df["cloud_provider"].fillna("").astype(str).str.strip()
    return ~values.isin(allowed_set)


def check_currency_rules(
    df: pd.DataFrame,
    expected_currency: str = "USD",
) -> Tuple[pd.Series, List[str], bool]:
    """Check currency consistency and return invalid mask, found codes, and flag."""
    if "currency" not in df.columns:
        return pd.Series(True, index=df.index), [], False

    normalized = df["currency"].fillna("").astype(str).str.strip().str.upper()
    currencies_found = sorted(c for c in normalized.unique().tolist() if c)
    expected = expected_currency.strip().upper()

    invalid_mask = normalized.ne(expected)
    is_consistent = len(currencies_found) == 1 and currencies_found[0] == expected
    return invalid_mask, currencies_found, is_consistent


def find_business_key_duplicates(
    df: pd.DataFrame,
    business_keys: Iterable[str] = BUSINESS_KEY_COLUMNS,
) -> Tuple[pd.Series, int]:
    """Identify duplicate records using business keys.

    Returns ``(involved_mask, extra_duplicate_count)`` where ``involved_mask``
    marks all rows sharing a duplicated business key and ``extra_duplicate_count``
    counts duplicate occurrences beyond the first.
    """
    keys = [col for col in business_keys if col in df.columns]
    if not keys:
        return pd.Series(False, index=df.index), 0

    extra_count = int(df.duplicated(subset=keys, keep="first").sum())
    involved_mask = df.duplicated(subset=keys, keep=False)
    return involved_mask, extra_count


def _append_issue_records(
    issues: List[Dict[str, Any]],
    df: pd.DataFrame,
    mask: pd.Series,
    rule_name: str,
    severity: str,
    description: str,
) -> None:
    """Append structured issue details for every row flagged by ``mask``."""
    for idx in df.index[mask]:
        row = df.loc[idx]
        billing_date_val = row.get("billing_date", "")
        if hasattr(billing_date_val, "strftime") and not pd.isna(billing_date_val):
            billing_date_str = billing_date_val.strftime("%Y-%m-%d")
        else:
            billing_date_str = str(billing_date_val)

        issues.append(
            {
                "row_index": int(idx),
                "rule": rule_name,
                "severity": severity,
                "description": description,
                "billing_date": billing_date_str,
                "cloud_provider": str(row.get("cloud_provider", "")),
                "service_name": str(row.get("service_name", "")),
                "cost": None if pd.isna(row.get("cost")) else str(row.get("cost")),
            }
        )


def validate_billing_data(
    df: pd.DataFrame,
    dataset_name: str = "cleaned_billing.parquet",
    allowed_providers: Iterable[str] = ("AWS", "Azure"),
    expected_currency: str = "USD",
    business_keys: Iterable[str] = BUSINESS_KEY_COLUMNS,
) -> Tuple[pd.DataFrame, DataQualityReport]:
    """Run all validation rules and return annotated DataFrame + quality report.

    No records are deleted; invalid and suspicious rows are explicitly flagged
    for review.
    """
    annotated = df.copy()
    missing_cols = validate_required_columns(annotated, REQUIRED_COLUMNS)
    missing_by_col = inspect_missing_values(annotated)
    missing_total = sum(missing_by_col.values())

    if missing_cols:
        issues = [
            {
                "row_index": None,
                "rule": "missing_required_columns",
                "severity": "error",
                "description": f"Missing required columns: {missing_cols}",
            }
        ]
        annotated["is_valid"] = False
        annotated["needs_review"] = True
        annotated["validation_issues"] = f"missing_required_columns: {missing_cols}"
        report = DataQualityReport(
            dataset_name=dataset_name,
            total_records_checked=len(annotated),
            valid_records=0,
            invalid_records=len(annotated),
            suspicious_records_flagged=0,
            missing_values_total=missing_total,
            missing_values_by_column=missing_by_col,
            duplicate_records=0,
            currencies_found=[],
            currency_consistent=False,
            missing_required_columns=missing_cols,
            validation_issues=issues,
        )
        return annotated, report

    # Mandatory missing values mask across REQUIRED_COLUMNS.
    missing_mandatory_mask = pd.Series(False, index=annotated.index)
    for col in REQUIRED_COLUMNS:
        series = annotated[col]
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            col_missing = series.isna() | series.fillna("").astype(str).str.strip().eq("")
        else:
            col_missing = series.isna()
        missing_mandatory_mask = missing_mandatory_mask | col_missing

    invalid_date_mask = check_billing_dates(annotated)
    numeric_checks = check_numeric_and_value_bounds(annotated)
    invalid_provider_mask = check_cloud_providers(annotated, allowed_providers)
    invalid_currency_mask, currencies_found, currency_consistent = check_currency_rules(
        annotated, expected_currency=expected_currency
    )
    duplicate_mask, duplicate_count = find_business_key_duplicates(
        annotated, business_keys=business_keys
    )

    error_rules: List[Tuple[str, pd.Series, str]] = [
        ("missing_mandatory_value", missing_mandatory_mask, "Missing required column value"),
        ("invalid_billing_date", invalid_date_mask, "Billing date is missing or not YYYY-MM-DD"),
        ("non_numeric_usage", numeric_checks["non_numeric_usage"], "Usage quantity is not numeric"),
        ("non_numeric_cost", numeric_checks["non_numeric_cost"], "Cost is not numeric"),
        ("negative_usage", numeric_checks["negative_usage"], "Usage quantity is negative (< 0)"),
        ("negative_cost", numeric_checks["negative_cost"], "Cost is negative (< 0)"),
        ("invalid_cloud_provider", invalid_provider_mask, "Unexpected cloud provider name"),
        ("inconsistent_currency", invalid_currency_mask, f"Currency differs from {expected_currency}"),
        ("duplicate_business_key", duplicate_mask, "Duplicate record detected by business keys"),
    ]

    warning_rules: List[Tuple[str, pd.Series, str]] = [
        (
            "zero_cost_positive_usage",
            numeric_checks["zero_cost_positive_usage"],
            "Cost is 0.0 while usage quantity > 0 (review free-tier or unbilled usage)",
        ),
        (
            "positive_cost_zero_usage",
            numeric_checks["positive_cost_zero_usage"],
            "Cost > 0 while usage quantity is 0.0 (review fixed fee or usage anomaly)",
        ),
    ]

    issues: List[Dict[str, Any]] = []
    invalid_row_mask = pd.Series(False, index=annotated.index)
    suspicious_row_mask = pd.Series(False, index=annotated.index)
    row_labels: List[List[str]] = [[] for _ in range(len(annotated))]

    for rule_name, mask, desc in error_rules:
        invalid_row_mask = invalid_row_mask | mask
        _append_issue_records(issues, annotated, mask, rule_name, "error", desc)
        for pos, flagged in enumerate(mask.tolist()):
            if flagged:
                row_labels[pos].append(rule_name)

    for rule_name, mask, desc in warning_rules:
        suspicious_row_mask = suspicious_row_mask | mask
        _append_issue_records(issues, annotated, mask, rule_name, "warning", desc)
        for pos, flagged in enumerate(mask.tolist()):
            if flagged:
                row_labels[pos].append(rule_name)

    annotated["is_valid"] = ~invalid_row_mask
    annotated["needs_review"] = invalid_row_mask | suspicious_row_mask
    annotated["validation_issues"] = [
        "; ".join(labels) if labels else "none" for labels in row_labels
    ]

    total_checked = len(annotated)
    invalid_count = int(invalid_row_mask.sum())
    valid_count = total_checked - invalid_count
    suspicious_count = int(suspicious_row_mask.sum())

    report = DataQualityReport(
        dataset_name=dataset_name,
        total_records_checked=total_checked,
        valid_records=valid_count,
        invalid_records=invalid_count,
        suspicious_records_flagged=suspicious_count,
        missing_values_total=missing_total,
        missing_values_by_column=missing_by_col,
        duplicate_records=duplicate_count,
        currencies_found=currencies_found,
        currency_consistent=currency_consistent,
        missing_required_columns=[],
        validation_issues=issues,
    )
    return annotated, report


def _render_markdown_report(report: DataQualityReport) -> str:
    """Format a DataQualityReport as a clean Markdown report."""
    lines = [
        "# FinOpsFlow Data Quality & Validation Report",
        "",
        f"- **Dataset Checked:** `{report.dataset_name}`",
        f"- **Total Records Checked:** {report.total_records_checked}",
        f"- **Valid Records:** {report.valid_records}",
        f"- **Invalid Records:** {report.invalid_records}",
        f"- **Suspicious Records Flagged for Review:** {report.suspicious_records_flagged}",
        f"- **Missing Values (Total):** {report.missing_values_total}",
        f"- **Duplicate Records (Business Keys):** {report.duplicate_records}",
        f"- **Currencies Found:** {', '.join(report.currencies_found) if report.currencies_found else 'None'}",
        f"- **Currency Consistent:** {report.currency_consistent}",
        "",
        "## Missing Values by Column",
        "",
        "| Column | Missing Count |",
        "|---|---|",
    ]
    for col, count in report.missing_values_by_column.items():
        lines.append(f"| `{col}` | {count} |")

    lines.extend(["", "## Validation Issues", ""])
    if not report.validation_issues:
        lines.append("No validation errors or suspicious records detected.")
    else:
        lines.append("| Row Index | Rule | Severity | Description |")
        lines.append("|---|---|---|---|")
        for issue in report.validation_issues:
            lines.append(
                f"| {issue.get('row_index')} | `{issue.get('rule')}` | "
                f"{issue.get('severity')} | {issue.get('description')} |"
            )

    lines.append("")
    return "\n".join(lines)


def save_validation_report(
    report: DataQualityReport,
    output_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Save data quality report as JSON and Markdown inside ``reports/``."""
    target_dir = Path(output_dir) if output_dir is not None else get_reports_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    json_path = target_dir / "data_quality_report.json"
    md_path = target_dir / "data_quality_report.md"

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(report.to_dict(), file, indent=2)

    md_path.write_text(_render_markdown_report(report), encoding="utf-8")

    return {"json": json_path, "markdown": md_path}


def run_validation_pipeline(
    input_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Tuple[pd.DataFrame, DataQualityReport, Dict[str, Path]]:
    """Load the cleaned dataset, validate all rules, and save quality reports."""
    config = load_config(config_path)
    allowed_providers = config.get("cloud_providers", ["AWS", "Azure"])
    expected_currency = config.get("project", {}).get("currency", "USD")

    cleaned_df, source_path = load_cleaned_billing(input_path=input_path)
    annotated_df, report = validate_billing_data(
        cleaned_df,
        dataset_name=source_path.name,
        allowed_providers=allowed_providers,
        expected_currency=expected_currency,
    )
    report_paths = save_validation_report(report, output_dir=output_dir)
    return annotated_df, report, report_paths


if __name__ == "__main__":
    _, quality_report, saved_reports = run_validation_pipeline()
    print(quality_report.format_text())
    print("\nSaved reports:")
    for fmt, report_path in saved_reports.items():
        print(f"  - {fmt}: {report_path}")
