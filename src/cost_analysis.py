"""Cloud cost analysis module for FinOpsFlow (Day 7).

Reuses the validated billing dataset and EDA aggregation helpers to compute
total, provider-wise (AWS and Azure separately), service-wise, region-wise, and
period-wise expenditure metrics, detect notable period-over-period cost
changes, and export summary tables, charts, and a documented report.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px

from src.data_collection import DEFAULT_CONFIG_PATH
from src.data_validation import get_reports_dir
from src.eda_analysis import (
    PROVIDER_COLORS,
    _df_to_markdown_table,
    analyze_by_provider,
    analyze_by_region,
    analyze_by_service,
    analyze_monthly_trends,
    load_validated_billing,
)


def _ensure_consistent_currency(df: pd.DataFrame) -> str:
    """Verify the DataFrame contains a single currency before aggregating costs."""
    currencies = sorted(
        df["currency"].dropna().astype(str).str.strip().str.upper().unique().tolist()
    )
    if len(currencies) != 1:
        raise ValueError(
            "Consistent single currency is required for cost comparisons; "
            f"found: {currencies}"
        )
    return currencies[0]


def calculate_total_expenditure(df: pd.DataFrame) -> float:
    """Calculate total cloud expenditure across all validated records."""
    if df.empty:
        raise ValueError("Cannot calculate expenditure for an empty dataset.")
    _ensure_consistent_currency(df)
    return round(float(df["cost"].sum()), 2)


def calculate_provider_expenditure(
    df: pd.DataFrame,
    provider_name: str,
) -> Dict[str, Any]:
    """Calculate expenditure metrics for a single cloud provider separately."""
    _ensure_consistent_currency(df)
    total_all = float(df["cost"].sum())
    provider_df = df.loc[
        df["cloud_provider"].astype(str).str.strip().str.lower()
        == provider_name.strip().lower()
    ]

    if provider_df.empty:
        return {
            "cloud_provider": provider_name,
            "record_count": 0,
            "total_cost": 0.0,
            "share_pct": 0.0,
            "mean_cost": 0.0,
            "median_cost": 0.0,
            "min_cost": 0.0,
            "max_cost": 0.0,
        }

    provider_total = float(provider_df["cost"].sum())
    share_pct = (provider_total / total_all * 100.0) if total_all > 0 else 0.0

    return {
        "cloud_provider": str(provider_df["cloud_provider"].iloc[0]),
        "record_count": int(len(provider_df)),
        "total_cost": round(provider_total, 2),
        "share_pct": round(share_pct, 2),
        "mean_cost": round(float(provider_df["cost"].mean()), 2),
        "median_cost": round(float(provider_df["cost"].median()), 2),
        "min_cost": round(float(provider_df["cost"].min()), 2),
        "max_cost": round(float(provider_df["cost"].max()), 2),
    }


def calculate_service_contributions(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate service-wise expenditure, rank, and cumulative cost share."""
    _ensure_consistent_currency(df)
    service_df = analyze_by_service(df).copy()
    service_df["rank"] = range(1, len(service_df) + 1)
    total_spend = float(service_df["total_cost"].sum())
    service_df["cumulative_share_pct"] = (
        (service_df["total_cost"].cumsum() / total_spend) * 100.0
        if total_spend > 0
        else 0.0
    ).round(2)
    cols = [
        "rank",
        "cloud_provider",
        "service_name",
        "record_count",
        "total_cost",
        "mean_cost",
        "total_usage",
        "cost_share_pct",
        "cumulative_share_pct",
    ]
    return service_df.loc[:, cols]


def identify_highest_cost_services(
    service_df: pd.DataFrame,
    top_n: int = 5,
) -> Dict[str, Any]:
    """Identify the highest-cost services overall and per cloud provider."""
    if service_df.empty:
        return {"top_overall": [], "top_by_provider": {}}

    top_overall = service_df.head(top_n).to_dict(orient="records")
    top_by_provider: Dict[str, Dict[str, Any]] = {}
    for provider, group in service_df.groupby("cloud_provider", sort=True):
        top_row = group.sort_values("total_cost", ascending=False).iloc[0]
        top_by_provider[str(provider)] = top_row.to_dict()

    return {
        "top_overall": top_overall,
        "top_by_provider": top_by_provider,
    }


def analyze_period_expenditure(df: pd.DataFrame) -> pd.DataFrame:
    """Analyze monthly expenditure totals by provider and month-over-month delta."""
    _ensure_consistent_currency(df)
    monthly_df = analyze_monthly_trends(df)
    pivot = (
        monthly_df.pivot(
            index="billing_month", columns="cloud_provider", values="total_cost"
        )
        .fillna(0.0)
        .sort_index()
    )

    for expected_provider in ("AWS", "Azure"):
        if expected_provider not in pivot.columns:
            pivot[expected_provider] = 0.0

    period_df = pivot.reset_index()
    period_df.columns.name = None
    period_df = period_df.rename(
        columns={"AWS": "aws_cost", "Azure": "azure_cost"}
    )
    provider_cols = [c for c in period_df.columns if c != "billing_month"]
    period_df["total_cost"] = period_df[provider_cols].sum(axis=1).round(2)
    period_df["mom_change"] = period_df["total_cost"].diff().round(2)
    prev_cost = period_df["total_cost"].shift(1)
    period_df["mom_change_pct"] = (
        (period_df["mom_change"] / prev_cost.where(prev_cost > 0)) * 100.0
    ).round(2)
    return period_df


def compare_providers(df: pd.DataFrame) -> Dict[str, Any]:
    """Compare AWS and Azure expenditure totals, shares, and differences."""
    _ensure_consistent_currency(df)
    provider_df = analyze_by_provider(df)
    aws_summary = calculate_provider_expenditure(df, "AWS")
    azure_summary = calculate_provider_expenditure(df, "Azure")

    cost_difference = round(
        aws_summary["total_cost"] - azure_summary["total_cost"], 2
    )
    pct_difference_vs_azure = (
        round((cost_difference / azure_summary["total_cost"]) * 100.0, 2)
        if azure_summary["total_cost"] > 0
        else None
    )

    return {
        "provider_table": provider_df,
        "aws": aws_summary,
        "azure": azure_summary,
        "aws_minus_azure_cost": cost_difference,
        "aws_vs_azure_pct_diff": pct_difference_vs_azure,
    }


def detect_unusual_cost_changes(
    df: pd.DataFrame,
    threshold_pct: float = 25.0,
    min_periods: int = 2,
) -> Dict[str, Any]:
    """Inspect period-over-period cost changes per service for review.

    A large change is flagged for investigation only and is not treated as a
    billing error automatically.
    """
    _ensure_consistent_currency(df)
    working = df.copy()
    working["billing_month"] = pd.to_datetime(
        working["billing_date"]
    ).dt.strftime("%Y-%m")

    distinct_months = sorted(working["billing_month"].unique().tolist())
    if len(distinct_months) < min_periods:
        return {
            "sufficient_history": False,
            "months_available": distinct_months,
            "threshold_pct": threshold_pct,
            "flagged_changes": [],
            "largest_changes": [],
        }

    service_monthly = (
        working.groupby(
            ["cloud_provider", "service_name", "billing_month"], as_index=False
        )["cost"]
        .sum()
        .sort_values(["cloud_provider", "service_name", "billing_month"])
    )

    service_monthly["previous_cost"] = service_monthly.groupby(
        ["cloud_provider", "service_name"]
    )["cost"].shift(1)
    service_monthly["cost_change"] = (
        service_monthly["cost"] - service_monthly["previous_cost"]
    ).round(2)
    service_monthly["pct_change"] = (
        (
            service_monthly["cost_change"]
            / service_monthly["previous_cost"].where(
                service_monthly["previous_cost"] > 0
            )
        )
        * 100.0
    ).round(2)

    deltas = service_monthly.dropna(subset=["pct_change"]).copy()
    deltas["abs_pct_change"] = deltas["pct_change"].abs()
    deltas = deltas.sort_values("abs_pct_change", ascending=False).drop(
        columns=["abs_pct_change"]
    )

    flagged = deltas.loc[deltas["pct_change"].abs() >= threshold_pct].copy()
    return {
        "sufficient_history": True,
        "months_available": distinct_months,
        "threshold_pct": threshold_pct,
        "flagged_changes": flagged.round(2).to_dict(orient="records"),
        "largest_changes": deltas.head(5).round(2).to_dict(orient="records"),
    }


def _chart_cost_concentration_pareto(
    service_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a Pareto chart of service cost and cumulative percentage share."""
    labels = [
        f"{row['service_name']}\n({row['cloud_provider']})"
        for _, row in service_df.iterrows()
    ]
    colors = [
        PROVIDER_COLORS.get(p, "#4C78A8") for p in service_df["cloud_provider"]
    ]

    fig, ax1 = plt.subplots(figsize=(11, 5.5))
    bars = ax1.bar(labels, service_df["total_cost"], color=colors, alpha=0.9)
    ax1.set_ylabel("Total Cost (USD)", fontsize=11)
    ax1.set_xlabel("Cloud Service", fontsize=11)
    ax1.tick_params(axis="x", rotation=25, labelsize=9)
    ax1.set_ylim(0, max(service_df["total_cost"]) * 1.18)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)

    for bar in bars:
        height = bar.get_height()
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            height + max(service_df["total_cost"]) * 0.015,
            f"${height:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax2 = ax1.twinx()
    ax2.plot(
        range(len(labels)),
        service_df["cumulative_share_pct"],
        color="#222222",
        marker="o",
        linewidth=2,
        label="Cumulative Share %",
    )
    ax2.axhline(80.0, color="#D62728", linestyle="--", linewidth=1.2, label="80% Threshold")
    ax2.set_ylabel("Cumulative Cost Share (%)", fontsize=11)
    ax2.set_ylim(0, 108)
    ax2.legend(loc="center right")

    ax1.set_title(
        "Service Cost Concentration & Cumulative Share (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _chart_provider_monthly_grouped(
    period_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a grouped bar chart comparing AWS and Azure monthly expenditure."""
    months = period_df["billing_month"].tolist()
    x_positions = list(range(len(months)))
    width = 0.35

    fig, ax = plt.subplots(figsize=(9, 5))
    aws_bars = ax.bar(
        [x - width / 2 for x in x_positions],
        period_df["aws_cost"],
        width=width,
        color=PROVIDER_COLORS["AWS"],
        label="AWS",
    )
    azure_bars = ax.bar(
        [x + width / 2 for x in x_positions],
        period_df["azure_cost"],
        width=width,
        color=PROVIDER_COLORS["Azure"],
        label="Azure",
    )

    max_val = max(
        float(period_df["aws_cost"].max()),
        float(period_df["azure_cost"].max()),
    )
    for bar in list(aws_bars) + list(azure_bars):
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height + max_val * 0.018,
            f"${height:,.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )

    ax.set_xticks(x_positions)
    ax.set_xticklabels(months)
    ax.set_title(
        "AWS vs Azure Monthly Expenditure Comparison (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Billing Month", fontsize=11)
    ax.set_ylabel("Total Cost (USD)", fontsize=11)
    ax.set_ylim(0, max_val * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend(title="Provider")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _chart_region_expenditure(
    region_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a horizontal bar chart of cloud expenditure by region."""
    plot_df = region_df.sort_values("total_cost", ascending=True).copy()
    labels = [
        f"{row['region']} ({row['cloud_provider']})"
        for _, row in plot_df.iterrows()
    ]
    colors = [
        PROVIDER_COLORS.get(p, "#4C78A8") for p in plot_df["cloud_provider"]
    ]

    fig, ax = plt.subplots(figsize=(9.5, max(4.2, len(plot_df) * 0.55)))
    bars = ax.barh(labels, plot_df["total_cost"], color=colors)
    max_val = float(plot_df["total_cost"].max()) if not plot_df.empty else 1.0

    for bar, (_, row) in zip(bars, plot_df.iterrows()):
        width = bar.get_width()
        ax.text(
            width + max_val * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"${width:,.2f} ({row['cost_share_pct']:.1f}%)",
            va="center",
            ha="left",
            fontsize=9,
        )

    legend_handles = [
        plt.Rectangle((0, 0), 1, 1, color=color, label=provider)
        for provider, color in PROVIDER_COLORS.items()
    ]
    ax.legend(handles=legend_handles, title="Provider", loc="lower right")
    ax.set_title(
        "Region-Wise Cloud Expenditure (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Total Cost (USD)", fontsize=11)
    ax.set_ylabel("Cloud Region", fontsize=11)
    ax.set_xlim(0, max_val * 1.25)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def create_cost_analysis_charts(
    service_df: pd.DataFrame,
    period_df: pd.DataFrame,
    region_df: pd.DataFrame,
    reports_dir: Path,
) -> Dict[str, Path]:
    """Generate Matplotlib PNG and Plotly HTML charts for Day 7 cost analysis."""
    figures_dir = reports_dir / "figures"
    interactive_dir = reports_dir / "interactive"
    figures_dir.mkdir(parents=True, exist_ok=True)
    interactive_dir.mkdir(parents=True, exist_ok=True)

    chart_paths: Dict[str, Path] = {
        "pareto_png": _chart_cost_concentration_pareto(
            service_df, figures_dir / "cost_concentration_pareto.png"
        ),
        "provider_monthly_png": _chart_provider_monthly_grouped(
            period_df, figures_dir / "provider_monthly_comparison.png"
        ),
    }

    # Interactive Plotly grouped monthly comparison
    melted_period = period_df[["billing_month", "aws_cost", "azure_cost"]].melt(
        id_vars=["billing_month"],
        value_vars=["aws_cost", "azure_cost"],
        var_name="provider_key",
        value_name="provider_cost",
    )
    melted_period["cloud_provider"] = melted_period["provider_key"].map(
        {"aws_cost": "AWS", "azure_cost": "Azure"}
    )
    fig_monthly_grouped = px.bar(
        melted_period,
        x="billing_month",
        y="provider_cost",
        color="cloud_provider",
        barmode="group",
        color_discrete_map=PROVIDER_COLORS,
        text="provider_cost",
        title="AWS vs Azure Monthly Expenditure Comparison (Synthetic Sample Data)",
        labels={
            "billing_month": "Billing Month",
            "provider_cost": "Total Cost (USD)",
            "cloud_provider": "Provider",
        },
    )
    fig_monthly_grouped.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    provider_monthly_html = interactive_dir / "provider_monthly_comparison.html"
    fig_monthly_grouped.write_html(str(provider_monthly_html), include_plotlyjs="cdn")
    chart_paths["provider_monthly_html"] = provider_monthly_html

    # Interactive Plotly service contribution chart
    service_plot = service_df.copy()
    service_plot["service_label"] = (
        service_plot["service_name"] + " (" + service_plot["cloud_provider"] + ")"
    )
    fig_pareto = px.bar(
        service_plot,
        x="service_label",
        y="total_cost",
        color="cloud_provider",
        color_discrete_map=PROVIDER_COLORS,
        hover_data=["cost_share_pct", "cumulative_share_pct"],
        text="cost_share_pct",
        title="Service Cost & Percentage Contribution (Synthetic Sample Data)",
        labels={
            "service_label": "Cloud Service",
            "total_cost": "Total Cost (USD)",
            "cloud_provider": "Provider",
            "cost_share_pct": "Share (%)",
        },
    )
    fig_pareto.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    pareto_html = interactive_dir / "cost_concentration_pareto.html"
    fig_pareto.write_html(str(pareto_html), include_plotlyjs="cdn")
    chart_paths["pareto_html"] = pareto_html

    if not region_df.empty:
        chart_paths["region_png"] = _chart_region_expenditure(
            region_df, figures_dir / "region_expenditure_comparison.png"
        )
        region_plot = region_df.sort_values("total_cost", ascending=True).copy()
        region_plot["region_label"] = (
            region_plot["region"] + " (" + region_plot["cloud_provider"] + ")"
        )
        fig_region = px.bar(
            region_plot,
            x="total_cost",
            y="region_label",
            color="cloud_provider",
            orientation="h",
            color_discrete_map=PROVIDER_COLORS,
            text="total_cost",
            title="Region-Wise Cloud Expenditure (Synthetic Sample Data)",
            labels={
                "total_cost": "Total Cost (USD)",
                "region_label": "Region",
                "cloud_provider": "Provider",
            },
        )
        fig_region.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
        region_html = interactive_dir / "region_expenditure_comparison.html"
        fig_region.write_html(str(region_html), include_plotlyjs="cdn")
        chart_paths["region_html"] = region_html

    return chart_paths


def _render_cost_analysis_markdown(
    currency: str,
    total_cost: float,
    comparison: Dict[str, Any],
    service_df: pd.DataFrame,
    top_services: Dict[str, Any],
    region_df: pd.DataFrame,
    period_df: pd.DataFrame,
    cost_changes: Dict[str, Any],
) -> str:
    """Render the Day 7 cost analysis Markdown report."""
    aws = comparison["aws"]
    azure = comparison["azure"]
    top_overall = top_services["top_overall"][0] if top_services["top_overall"] else None

    lines = [
        "# FinOpsFlow Day 7 – Cloud Cost Analysis Report",
        "",
        "> [!IMPORTANT]",
        "> **Synthetic Data Notice:** All expenditure figures below are calculated from FinOpsFlow's synthetic sample datasets (`aws_billing_sample.csv` and `azure_billing_sample.csv`) and do **not** represent actual AWS or Microsoft Azure customer bills.",
        "",
        "## 1. Executive Cost Summary",
        "",
        f"- **Currency:** {currency}",
        f"- **Total Cloud Expenditure:** ${total_cost:,.2f}",
        f"- **AWS Expenditure:** ${aws['total_cost']:,.2f} ({aws['share_pct']:.2f}% across {aws['record_count']} records)",
        f"- **Azure Expenditure:** ${azure['total_cost']:,.2f} ({azure['share_pct']:.2f}% across {azure['record_count']} records)",
        f"- **AWS vs Azure Difference:** ${comparison['aws_minus_azure_cost']:,.2f} "
        + (
            f"({comparison['aws_vs_azure_pct_diff']:+.2f}% relative to Azure)"
            if comparison["aws_vs_azure_pct_diff"] is not None
            else ""
        ),
    ]

    if top_overall is not None:
        lines.append(
            f"- **Highest-Cost Service Overall:** `{top_overall['service_name']}` "
            f"({top_overall['cloud_provider']}) at ${top_overall['total_cost']:,.2f} "
            f"({top_overall['cost_share_pct']:.2f}% of total spend)"
        )

    lines.extend(
        [
            "",
            "## 2. Provider-Wise Expenditure Comparison",
            "",
            _df_to_markdown_table(comparison["provider_table"]),
            "",
            "## 3. Service-Wise Expenditure & Percentage Contribution",
            "",
            _df_to_markdown_table(service_df),
            "",
            "## 4. Region-Wise Expenditure",
            "",
            _df_to_markdown_table(region_df),
            "",
            "## 5. Period-Wise Expenditure (Monthly)",
            "",
            _df_to_markdown_table(period_df),
            "",
            "## 6. Unusual Cost Change Review",
            "",
            f"- **Months Analyzed:** {', '.join(cost_changes['months_available']) if cost_changes['months_available'] else 'None'}",
            f"- **Review Threshold:** >= {cost_changes['threshold_pct']:.1f}% period-over-period change per service",
            f"- **Flagged Unusual Changes:** {len(cost_changes['flagged_changes'])}",
            "",
        ]
    )

    if cost_changes["flagged_changes"]:
        flagged_df = pd.DataFrame(cost_changes["flagged_changes"])
        lines.append(_df_to_markdown_table(flagged_df))
    else:
        lines.append(
            "No individual service crossed the period-over-period threshold in the available 3-month sample. "
            "Largest observed service-level month-over-month shifts are listed below for transparency:"
        )
        lines.append("")
        if cost_changes["largest_changes"]:
            lines.append(_df_to_markdown_table(pd.DataFrame(cost_changes["largest_changes"])))

    lines.extend(
        [
            "",
            "## 7. Methodology & Limitations",
            "",
            "1. **Synthetic Sample Scope:** The dataset covers 36 synthetic records across 3 calendar months (`2026-10` to `2026-12`, with December records through `2026-12-11`).",
            "2. **Limited Time Series:** Three monthly data points are sufficient for basic month-over-month deltas, not seasonal baselines or automated anomaly forecasting.",
            "3. **Cost Increases Are Not Errors:** Month-over-month increases may reflect expected workload growth; flagged shifts require operational context before acting.",
            "4. **No Savings Recommendations Invented:** Without utilization/rightsizing telemetry or user-activity counts (to be integrated in later stages), no speculative savings figures are claimed.",
            "",
        ]
    )
    return "\n".join(lines)


def save_cost_analysis_outputs(
    currency: str,
    total_cost: float,
    comparison: Dict[str, Any],
    service_df: pd.DataFrame,
    top_services: Dict[str, Any],
    region_df: pd.DataFrame,
    period_df: pd.DataFrame,
    cost_changes: Dict[str, Any],
    reports_dir: Path,
) -> Dict[str, Path]:
    """Save summary CSV tables, JSON results, and Markdown report to ``reports/``."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    tables_dir = reports_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)

    provider_csv = tables_dir / "cost_by_provider.csv"
    service_csv = tables_dir / "cost_by_service.csv"
    region_csv = tables_dir / "cost_by_region.csv"
    period_csv = tables_dir / "cost_by_period.csv"

    comparison["provider_table"].to_csv(provider_csv, index=False)
    service_df.to_csv(service_csv, index=False)
    region_df.to_csv(region_csv, index=False)
    period_df.to_csv(period_csv, index=False)

    summary_json = reports_dir / "cost_analysis_summary.json"
    payload = {
        "data_notice": "Synthetic sample data for development/testing only.",
        "currency": currency,
        "total_expenditure": total_cost,
        "aws_expenditure": comparison["aws"],
        "azure_expenditure": comparison["azure"],
        "provider_comparison": {
            "aws_minus_azure_cost": comparison["aws_minus_azure_cost"],
            "aws_vs_azure_pct_diff": comparison["aws_vs_azure_pct_diff"],
        },
        "highest_cost_services": top_services,
        "service_expenditure": service_df.to_dict(orient="records"),
        "region_expenditure": region_df.to_dict(orient="records"),
        "period_expenditure": period_df.to_dict(orient="records"),
        "unusual_cost_changes": cost_changes,
    }
    with summary_json.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    report_md = reports_dir / "cost_analysis_report.md"
    report_md.write_text(
        _render_cost_analysis_markdown(
            currency=currency,
            total_cost=total_cost,
            comparison=comparison,
            service_df=service_df,
            top_services=top_services,
            region_df=region_df,
            period_df=period_df,
            cost_changes=cost_changes,
        ),
        encoding="utf-8",
    )

    return {
        "provider_csv": provider_csv,
        "service_csv": service_csv,
        "region_csv": region_csv,
        "period_csv": period_csv,
        "cost_analysis_json": summary_json,
        "cost_analysis_report_md": report_md,
    }


def run_cost_analysis_pipeline(
    input_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
    top_n: int = 5,
    spike_threshold_pct: float = 25.0,
) -> Tuple[Dict[str, Any], Dict[str, Path]]:
    """Run the full Day 7 cloud cost analysis workflow."""
    reports_dir = (
        Path(output_dir)
        if output_dir is not None
        else get_reports_dir(config_path=config_path)
    )
    valid_df = load_validated_billing(
        input_path=input_path, config_path=config_path
    )
    currency = _ensure_consistent_currency(valid_df)

    total_cost = calculate_total_expenditure(valid_df)
    comparison = compare_providers(valid_df)
    service_df = calculate_service_contributions(valid_df)
    top_services = identify_highest_cost_services(service_df, top_n=top_n)
    region_df = analyze_by_region(valid_df)
    period_df = analyze_period_expenditure(valid_df)
    cost_changes = detect_unusual_cost_changes(
        valid_df, threshold_pct=spike_threshold_pct
    )

    chart_paths = create_cost_analysis_charts(
        service_df=service_df,
        period_df=period_df,
        region_df=region_df,
        reports_dir=reports_dir,
    )
    output_paths = save_cost_analysis_outputs(
        currency=currency,
        total_cost=total_cost,
        comparison=comparison,
        service_df=service_df,
        top_services=top_services,
        region_df=region_df,
        period_df=period_df,
        cost_changes=cost_changes,
        reports_dir=reports_dir,
    )

    results = {
        "currency": currency,
        "total_cost": total_cost,
        "comparison": comparison,
        "service_df": service_df,
        "top_services": top_services,
        "region_df": region_df,
        "period_df": period_df,
        "cost_changes": cost_changes,
    }
    return results, {**chart_paths, **output_paths}


if __name__ == "__main__":
    analysis_results, saved_outputs = run_cost_analysis_pipeline()
    print("=== FinOpsFlow Day 7 Cloud Cost Analysis (Synthetic Sample Data) ===")
    print(f"Total Expenditure : ${analysis_results['total_cost']:,.2f} ({analysis_results['currency']})")
    print(
        f"AWS Expenditure   : ${analysis_results['comparison']['aws']['total_cost']:,.2f} "
        f"({analysis_results['comparison']['aws']['share_pct']:.2f}%)"
    )
    print(
        f"Azure Expenditure : ${analysis_results['comparison']['azure']['total_cost']:,.2f} "
        f"({analysis_results['comparison']['azure']['share_pct']:.2f}%)"
    )
    print("\nService Contributions:")
    print(analysis_results["service_df"].to_string(index=False))
    print("\nMonthly Period Breakdown:")
    print(analysis_results["period_df"].to_string(index=False))
    print(
        f"\nFlagged unusual changes (>= {analysis_results['cost_changes']['threshold_pct']}%): "
        f"{len(analysis_results['cost_changes']['flagged_changes'])}"
    )
    print("\nSaved files:")
    for key, path in saved_outputs.items():
        print(f"  - {key}: {path}")
