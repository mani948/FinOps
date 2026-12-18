"""Unit economics and Cost per Premium User module for FinOpsFlow (Day 8).

Combines validated monthly cloud expenditure with synthetic user activity data
to compute Cost per Premium User, Cost per Active User, and period-over-period
unit economics trends while safely handling zero or missing user counts.
"""

import json
import math
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.cost_analysis import (
    _ensure_consistent_currency,
    analyze_period_expenditure,
)
from src.data_collection import DEFAULT_CONFIG_PATH, get_raw_data_dir
from src.data_integration import get_processed_data_dir
from src.data_validation import get_reports_dir
from src.eda_analysis import _df_to_markdown_table, load_validated_billing


USER_REQUIRED_COLUMNS: Tuple[str, ...] = (
    "billing_period",
    "total_active_users",
    "premium_users",
)


def safe_divide_metric(
    numerator: Optional[float],
    denominator: Optional[float],
) -> Optional[float]:
    """Safely divide ``numerator`` by ``denominator`` without division errors.

    Returns ``None`` if either value is missing/NaN or if ``denominator <= 0``.
    """
    if numerator is None or denominator is None:
        return None
    if pd.isna(numerator) or pd.isna(denominator):
        return None

    num_val = float(numerator)
    den_val = float(denominator)
    if math.isnan(num_val) or math.isnan(den_val) or den_val <= 0:
        return None

    return num_val / den_val


def load_user_activity(
    raw_dir: Optional[Union[str, Path]] = None,
    filename: str = "user_activity_sample.csv",
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> pd.DataFrame:
    """Load the user activity CSV dataset from ``data/raw/``."""
    base_dir = (
        Path(raw_dir)
        if raw_dir is not None
        else get_raw_data_dir(config_path=config_path)
    )
    file_path = base_dir / filename
    if not file_path.is_file():
        raise FileNotFoundError(f"User activity dataset not found: {file_path}")

    df = pd.read_csv(file_path)
    if df.empty:
        raise ValueError(f"User activity dataset is empty: {file_path}")

    missing_cols = [col for col in USER_REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"User activity dataset missing required columns: {missing_cols}"
        )

    return df


def validate_user_activity(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and standardize user activity records across billing periods.

    Zero or missing ``premium_users`` / ``total_active_users`` values are kept
    for safe division handling downstream; negative counts, duplicate periods,
    and ``premium_users > total_active_users`` raise ``ValueError``.
    """
    if df.empty:
        raise ValueError("Cannot validate an empty user activity dataset.")

    missing_cols = [col for col in USER_REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"User activity dataset missing required columns: {missing_cols}"
        )

    validated = df.copy()
    if validated["billing_period"].isna().any():
        raise ValueError("User activity dataset contains missing billing_period values.")

    # Normalize YYYY-MM or YYYY-MM-DD strings into YYYY-MM periods.
    parsed_periods = pd.to_datetime(
        validated["billing_period"].astype(str).str.strip(),
        format="mixed",
        errors="coerce",
    )
    if parsed_periods.isna().any():
        raise ValueError(
            "User activity 'billing_period' contains invalid date/period formats."
        )
    validated["billing_period"] = parsed_periods.dt.strftime("%Y-%m")

    if validated["billing_period"].duplicated().any():
        dups = validated.loc[
            validated["billing_period"].duplicated(), "billing_period"
        ].tolist()
        raise ValueError(f"Duplicate billing_period entries found: {dups}")

    for col in ("total_active_users", "premium_users"):
        raw_series = validated[col]
        numeric_series = pd.to_numeric(raw_series, errors="coerce")
        non_numeric_mask = raw_series.notna() & numeric_series.isna()
        if non_numeric_mask.any():
            raise ValueError(f"Column '{col}' contains non-numeric values.")
        if (numeric_series < 0).any():
            raise ValueError(f"Column '{col}' cannot contain negative user counts.")
        validated[col] = numeric_series.astype("float64")

    both_present = (
        validated["total_active_users"].notna()
        & validated["premium_users"].notna()
    )
    invalid_ratio = both_present & (
        validated["premium_users"] > validated["total_active_users"]
    )
    if invalid_ratio.any():
        raise ValueError(
            "premium_users cannot exceed total_active_users in any period."
        )

    if "user_category" not in validated.columns:
        validated["user_category"] = "all_tiers"
    if "data_source" not in validated.columns:
        validated["data_source"] = "unknown"

    return validated.sort_values("billing_period").reset_index(drop=True)


def combine_cost_and_user_activity(
    period_cost_df: pd.DataFrame,
    user_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Combine monthly cloud expenditure and user activity by billing period."""
    cost_periods = set(period_cost_df["billing_month"].astype(str))
    user_periods = set(user_df["billing_period"].astype(str))

    merged = pd.merge(
        period_cost_df,
        user_df,
        left_on="billing_month",
        right_on="billing_period",
        how="inner",
    ).sort_values("billing_month").reset_index(drop=True)

    if merged.empty:
        raise ValueError(
            "No overlapping billing periods found between cloud expenditure "
            f"({sorted(cost_periods)}) and user activity ({sorted(user_periods)})."
        )

    alignment = {
        "matched_periods": sorted(cost_periods & user_periods),
        "unmatched_billing_periods": sorted(cost_periods - user_periods),
        "unmatched_user_periods": sorted(user_periods - cost_periods),
    }
    return merged, alignment


def calculate_unit_economics(merged_df: pd.DataFrame) -> pd.DataFrame:
    """Calculate Cost per Premium User and Cost per Active User per period."""
    result = merged_df.copy()

    cost_per_premium = []
    cost_per_active = []
    premium_share = []
    statuses = []

    for _, row in result.iterrows():
        total_cost = row.get("total_cost")
        premium_users = row.get("premium_users")
        active_users = row.get("total_active_users")

        cpp = safe_divide_metric(total_cost, premium_users)
        cpa = safe_divide_metric(total_cost, active_users)
        share = safe_divide_metric(premium_users, active_users)

        cost_per_premium.append(round(cpp, 2) if cpp is not None else float("nan"))
        cost_per_active.append(round(cpa, 2) if cpa is not None else float("nan"))
        premium_share.append(
            round(share * 100.0, 2) if share is not None else float("nan")
        )

        if cpp is None:
            statuses.append("missing_or_zero_premium_users")
        elif cpa is None:
            statuses.append("missing_or_zero_active_users")
        else:
            statuses.append("valid")

    result["cost_per_premium_user"] = pd.Series(cost_per_premium, dtype="float64")
    result["cost_per_active_user"] = pd.Series(cost_per_active, dtype="float64")
    result["premium_user_share_pct"] = pd.Series(premium_share, dtype="float64")
    result["unit_economics_status"] = statuses

    result["mom_cost_per_premium_change"] = (
        result["cost_per_premium_user"].diff().round(2)
    )
    prev_cpp = result["cost_per_premium_user"].shift(1)
    result["mom_cost_per_premium_pct"] = (
        (
            result["mom_cost_per_premium_change"]
            / prev_cpp.where(prev_cpp > 0)
        )
        * 100.0
    ).round(2)

    return result


def compute_unit_economics_summary(
    unit_df: pd.DataFrame,
    currency: str,
    alignment: Dict[str, Any],
) -> Dict[str, Any]:
    """Summarize multi-period unit economics metrics safely."""
    total_cloud_cost = round(float(unit_df["total_cost"].sum()), 2)
    total_premium_user_months = float(unit_df["premium_users"].fillna(0).sum())
    total_active_user_months = float(unit_df["total_active_users"].fillna(0).sum())

    overall_cpp = safe_divide_metric(total_cloud_cost, total_premium_user_months)
    overall_cpa = safe_divide_metric(total_cloud_cost, total_active_user_months)

    valid_cpp = unit_df["cost_per_premium_user"].dropna()
    valid_cpa = unit_df["cost_per_active_user"].dropna()

    return {
        "currency": currency,
        "periods_analyzed": len(unit_df),
        "period_alignment": alignment,
        "total_cloud_cost": total_cloud_cost,
        "total_premium_user_months": int(total_premium_user_months),
        "total_active_user_months": int(total_active_user_months),
        "overall_cost_per_premium_user_month": (
            round(overall_cpp, 2) if overall_cpp is not None else None
        ),
        "overall_cost_per_active_user_month": (
            round(overall_cpa, 2) if overall_cpa is not None else None
        ),
        "avg_monthly_cost_per_premium_user": (
            round(float(valid_cpp.mean()), 2) if not valid_cpp.empty else None
        ),
        "avg_monthly_cost_per_active_user": (
            round(float(valid_cpa.mean()), 2) if not valid_cpa.empty else None
        ),
        "periods_with_zero_or_missing_premium": int(
            unit_df["cost_per_premium_user"].isna().sum()
        ),
    }


def _chart_cost_vs_premium_users(
    unit_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a dual-axis chart comparing Cloud Cost and Premium Users."""
    months = unit_df["billing_month"].tolist()
    fig, ax1 = plt.subplots(figsize=(9, 5))

    bars = ax1.bar(
        months,
        unit_df["total_cost"],
        width=0.45,
        color="#4C78A8",
        alpha=0.85,
        label="Total Cloud Cost (USD)",
    )
    ax1.set_xlabel("Billing Period", fontsize=11)
    ax1.set_ylabel("Total Cloud Cost (USD)", fontsize=11, color="#4C78A8")
    max_cost = float(unit_df["total_cost"].max()) if not unit_df.empty else 100.0
    ax1.set_ylim(0, max_cost * 1.22)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)

    for bar in bars:
        height = bar.get_height()
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            height + max_cost * 0.02,
            f"${height:,.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#2B4C7E",
        )

    ax2 = ax1.twinx()
    ax2.plot(
        months,
        unit_df["premium_users"],
        color="#E45756",
        marker="o",
        linewidth=2.4,
        label="Premium Users",
    )
    max_users = float(unit_df["premium_users"].max()) if unit_df["premium_users"].notna().any() else 100.0
    ax2.set_ylabel("Premium Users", fontsize=11, color="#E45756")
    ax2.set_ylim(0, max_users * 1.55)

    for month, users in zip(months, unit_df["premium_users"]):
        if pd.notna(users):
            ax2.annotate(
                f"{int(users):,}",
                (month, users),
                textcoords="offset points",
                xytext=(0, -14),
                ha="center",
                fontsize=9,
                fontweight="bold",
                color="#FFFFFF",
            )

    ax1.set_title(
        "Cloud Cost vs. Premium Users (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _chart_unit_metric_trend(
    unit_df: pd.DataFrame,
    metric_col: str,
    title: str,
    ylabel: str,
    line_color: str,
    output_path: Path,
) -> Path:
    """Save a Matplotlib trend line chart for a unit cost metric over time."""
    plot_df = unit_df.dropna(subset=[metric_col]).copy()
    fig, ax = plt.subplots(figsize=(8.5, 4.8))

    if not plot_df.empty:
        ax.plot(
            plot_df["billing_month"],
            plot_df[metric_col],
            color=line_color,
            marker="o",
            linewidth=2.4,
        )
        max_val = float(plot_df[metric_col].max())
        ax.set_ylim(0, max_val * 1.25 if max_val > 0 else 1.0)
        for month, val in zip(plot_df["billing_month"], plot_df[metric_col]):
            ax.annotate(
                f"${val:,.2f}",
                (month, val),
                textcoords="offset points",
                xytext=(0, 9),
                ha="center",
                fontsize=10,
                fontweight="bold",
            )

    ax.set_title(title, fontsize=13, fontweight="bold", pad=14)
    ax.set_xlabel("Billing Period", fontsize=11)
    ax.set_ylabel(ylabel, fontsize=11)
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def create_unit_economics_charts(
    unit_df: pd.DataFrame,
    reports_dir: Path,
) -> Dict[str, Path]:
    """Generate Matplotlib PNG and Plotly HTML unit economics charts."""
    figures_dir = reports_dir / "figures"
    interactive_dir = reports_dir / "interactive"
    figures_dir.mkdir(parents=True, exist_ok=True)
    interactive_dir.mkdir(parents=True, exist_ok=True)

    cost_vs_users_png = _chart_cost_vs_premium_users(
        unit_df, figures_dir / "cloud_cost_vs_premium_users.png"
    )
    cpp_png = _chart_unit_metric_trend(
        unit_df,
        metric_col="cost_per_premium_user",
        title="Cost per Premium User Over Time (Synthetic Sample Data)",
        ylabel="Cost per Premium User (USD)",
        line_color="#E45756",
        output_path=figures_dir / "cost_per_premium_user_trend.png",
    )
    cpa_png = _chart_unit_metric_trend(
        unit_df,
        metric_col="cost_per_active_user",
        title="Cost per Active User Over Time (Synthetic Sample Data)",
        ylabel="Cost per Active User (USD)",
        line_color="#2CA02C",
        output_path=figures_dir / "cost_per_active_user_trend.png",
    )

    # Interactive Plotly dual-axis Cloud Cost vs Premium Users
    fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
    fig_dual.add_trace(
        go.Bar(
            x=unit_df["billing_month"],
            y=unit_df["total_cost"],
            name="Total Cloud Cost (USD)",
            marker_color="#4C78A8",
        ),
        secondary_y=False,
    )
    fig_dual.add_trace(
        go.Scatter(
            x=unit_df["billing_month"],
            y=unit_df["premium_users"],
            name="Premium Users",
            mode="lines+markers",
            line=dict(color="#E45756", width=3),
        ),
        secondary_y=True,
    )
    fig_dual.update_layout(
        title="Cloud Cost vs. Premium Users (Synthetic Sample Data)",
        xaxis_title="Billing Period",
    )
    fig_dual.update_yaxes(title_text="Total Cloud Cost (USD)", secondary_y=False)
    fig_dual.update_yaxes(title_text="Premium Users", secondary_y=True)
    cost_vs_users_html = interactive_dir / "cloud_cost_vs_premium_users.html"
    fig_dual.write_html(str(cost_vs_users_html), include_plotlyjs="cdn")

    # Interactive Plotly Cost per Premium User
    fig_cpp = px.line(
        unit_df.dropna(subset=["cost_per_premium_user"]),
        x="billing_month",
        y="cost_per_premium_user",
        markers=True,
        title="Cost per Premium User Over Time (Synthetic Sample Data)",
        labels={
            "billing_month": "Billing Period",
            "cost_per_premium_user": "Cost per Premium User (USD)",
        },
    )
    cpp_html = interactive_dir / "cost_per_premium_user_trend.html"
    fig_cpp.write_html(str(cpp_html), include_plotlyjs="cdn")

    # Interactive Plotly Cost per Active User
    fig_cpa = px.line(
        unit_df.dropna(subset=["cost_per_active_user"]),
        x="billing_month",
        y="cost_per_active_user",
        markers=True,
        title="Cost per Active User Over Time (Synthetic Sample Data)",
        labels={
            "billing_month": "Billing Period",
            "cost_per_active_user": "Cost per Active User (USD)",
        },
    )
    cpa_html = interactive_dir / "cost_per_active_user_trend.html"
    fig_cpa.write_html(str(cpa_html), include_plotlyjs="cdn")

    return {
        "cost_vs_users_png": cost_vs_users_png,
        "cost_per_premium_png": cpp_png,
        "cost_per_active_png": cpa_png,
        "cost_vs_users_html": cost_vs_users_html,
        "cost_per_premium_html": cpp_html,
        "cost_per_active_html": cpa_html,
    }


def _render_unit_economics_markdown(
    unit_df: pd.DataFrame,
    summary: Dict[str, Any],
) -> str:
    """Render the Day 8 unit economics Markdown report."""
    display_cols = [
        "billing_month",
        "total_cost",
        "total_active_users",
        "premium_users",
        "cost_per_premium_user",
        "cost_per_active_user",
        "premium_user_share_pct",
        "mom_cost_per_premium_pct",
        "unit_economics_status",
    ]
    display_df = unit_df.loc[:, [c for c in display_cols if c in unit_df.columns]]

    lines = [
        "# FinOpsFlow Day 8 – Unit Economics & Cost per Premium User Report",
        "",
        "> [!IMPORTANT]",
        "> **Synthetic Data Notice:** Both cloud billing figures and user counts (`user_activity_sample.csv`) are **synthetic sample datasets** created for development and testing. They do not represent real Infotact or customer metrics.",
        "",
        "## 1. Key Formula & Summary",
        "",
        "`Cost per Premium User = Total Cloud Cost / Number of Premium Users`",
        "",
        f"- **Currency:** {summary['currency']}",
        f"- **Billing Periods Analyzed:** {summary['periods_analyzed']} ({', '.join(summary['period_alignment']['matched_periods'])})",
        f"- **Combined Cloud Expenditure:** ${summary['total_cloud_cost']:,.2f}",
        f"- **Cumulative Premium User-Months:** {summary['total_premium_user_months']:,}",
        f"- **Cumulative Active User-Months:** {summary['total_active_user_months']:,}",
        f"- **Blended Cost per Premium User-Month:** ${summary['overall_cost_per_premium_user_month']:,.2f}",
        f"- **Average Monthly Cost per Premium User:** ${summary['avg_monthly_cost_per_premium_user']:,.2f}",
        f"- **Blended Cost per Active User-Month:** ${summary['overall_cost_per_active_user_month']:,.2f}",
        f"- **Average Monthly Cost per Active User:** ${summary['avg_monthly_cost_per_active_user']:,.2f}",
        "",
        "## 2. Monthly Unit Economics Breakdown",
        "",
        _df_to_markdown_table(display_df),
        "",
        "## 3. Calculation Examples (Synthetic Sample Data)",
        "",
    ]

    for _, row in unit_df.iterrows():
        if pd.notna(row["cost_per_premium_user"]):
            lines.append(
                f"- **{row['billing_month']}:** "
                f"`${row['total_cost']:,.2f} / {int(row['premium_users'])} premium users "
                f"= ${row['cost_per_premium_user']:,.2f}` per premium user "
                f"(and `${row['total_cost']:,.2f} / {int(row['total_active_users'])} active users "
                f"= ${row['cost_per_active_user']:,.2f}` per active user)."
            )

    lines.extend(
        [
            "",
            "## 4. Assumptions & Edge-Case Handling",
            "",
            "1. **Period Alignment:** Cloud billing rows are aggregated to `YYYY-MM` and inner-joined with `user_activity_sample.csv` on matching billing periods.",
            "2. **Zero or Missing User Counts:** `safe_divide_metric()` returns `None`/`NaN` whenever `premium_users` or `total_active_users` is `0` or missing, preventing `ZeroDivisionError` or `inf` values and marking `unit_economics_status` explicitly.",
            "3. **User-Months Interpretation:** Monthly user counts across multiple months represent monthly active/premium user-months (`user-months`), not deduplicated multi-month unique users.",
            "4. **Shared Infrastructure Assumption:** Total AWS + Azure cloud spend is divided across total active or premium users because resource-level tenant attribution tags are not present in the sample data.",
            "",
        ]
    )
    return "\n".join(lines)


def save_unit_economics_outputs(
    unit_df: pd.DataFrame,
    summary: Dict[str, Any],
    reports_dir: Path,
    processed_dir: Path,
) -> Dict[str, Path]:
    """Save unit economics CSVs, JSON summary, and Markdown report."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    tables_dir = reports_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    processed_csv = processed_dir / "unit_economics_monthly.csv"
    report_table_csv = tables_dir / "unit_economics_monthly.csv"
    summary_json = reports_dir / "unit_economics_summary.json"
    report_md = reports_dir / "unit_economics_report.md"

    unit_df.to_csv(processed_csv, index=False)
    unit_df.to_csv(report_table_csv, index=False)

    payload = {
        "data_notice": "Synthetic sample billing and user activity data for development/testing only.",
        "summary": summary,
        "monthly_unit_economics": unit_df.where(pd.notna(unit_df), None).to_dict(
            orient="records"
        ),
    }
    with summary_json.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    report_md.write_text(
        _render_unit_economics_markdown(unit_df, summary), encoding="utf-8"
    )

    return {
        "processed_unit_economics_csv": processed_csv,
        "report_table_csv": report_table_csv,
        "unit_economics_json": summary_json,
        "unit_economics_report_md": report_md,
    }


def run_unit_economics_pipeline(
    billing_input_path: Optional[Union[str, Path]] = None,
    user_raw_dir: Optional[Union[str, Path]] = None,
    reports_output_dir: Optional[Union[str, Path]] = None,
    processed_output_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> Tuple[pd.DataFrame, Dict[str, Any], Dict[str, Path]]:
    """Run the full Day 8 unit economics pipeline."""
    reports_dir = (
        Path(reports_output_dir)
        if reports_output_dir is not None
        else get_reports_dir(config_path=config_path)
    )
    processed_dir = (
        Path(processed_output_dir)
        if processed_output_dir is not None
        else get_processed_data_dir(config_path=config_path)
    )

    billing_df = load_validated_billing(
        input_path=billing_input_path, config_path=config_path
    )
    currency = _ensure_consistent_currency(billing_df)
    period_cost_df = analyze_period_expenditure(billing_df)

    raw_user_df = load_user_activity(
        raw_dir=user_raw_dir, config_path=config_path
    )
    user_df = validate_user_activity(raw_user_df)

    merged_df, alignment = combine_cost_and_user_activity(
        period_cost_df, user_df
    )
    unit_df = calculate_unit_economics(merged_df)
    summary = compute_unit_economics_summary(
        unit_df, currency=currency, alignment=alignment
    )

    chart_paths = create_unit_economics_charts(unit_df, reports_dir=reports_dir)
    output_paths = save_unit_economics_outputs(
        unit_df=unit_df,
        summary=summary,
        reports_dir=reports_dir,
        processed_dir=processed_dir,
    )
    return unit_df, summary, {**chart_paths, **output_paths}


if __name__ == "__main__":
    unit_table, unit_summary, saved_files = run_unit_economics_pipeline()
    print("=== FinOpsFlow Day 8 Unit Economics (Synthetic Sample Data) ===")
    print("Summary:", json.dumps(unit_summary, indent=2))
    print("\nMonthly Unit Economics:")
    print(
        unit_table[
            [
                "billing_month",
                "total_cost",
                "total_active_users",
                "premium_users",
                "cost_per_premium_user",
                "cost_per_active_user",
                "unit_economics_status",
            ]
        ].to_string(index=False)
    )
    print("\nSaved files:")
    for key, path in saved_files.items():
        print(f"  - {key}: {path}")
