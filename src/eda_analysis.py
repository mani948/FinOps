"""Exploratory Data Analysis (EDA) module for FinOpsFlow.

Loads the validated AWS and Microsoft Azure billing dataset, computes summary
statistics and expenditure breakdowns (by provider, service, region, and month),
generates Matplotlib (PNG) and Plotly (HTML) visualizations, and writes an EDA
summary report into ``reports/``.
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px

from src.data_collection import DEFAULT_CONFIG_PATH, load_config
from src.data_validation import (
    get_reports_dir,
    load_cleaned_billing,
    validate_billing_data,
)


PROVIDER_COLORS: Dict[str, str] = {
    "AWS": "#FF9900",
    "Azure": "#0078D4",
}


def load_validated_billing(
    input_path: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> pd.DataFrame:
    """Load the cleaned dataset, validate it, and return valid records."""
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

    if not report.currency_consistent:
        raise ValueError(
            "Cannot aggregate billing costs across inconsistent currencies: "
            f"{report.currencies_found}"
        )

    valid_df = annotated_df.loc[annotated_df["is_valid"]].copy()
    if valid_df.empty:
        raise ValueError("No valid billing records available for EDA.")

    valid_df["billing_date"] = pd.to_datetime(valid_df["billing_date"])
    valid_df["billing_month"] = valid_df["billing_date"].dt.strftime("%Y-%m")
    return valid_df


def _summary_metrics(series: pd.Series) -> Dict[str, float]:
    """Compute rounded descriptive statistics for a numeric cost series."""
    return {
        "record_count": int(series.count()),
        "total_cost": round(float(series.sum()), 2),
        "mean_cost": round(float(series.mean()), 2),
        "median_cost": round(float(series.median()), 2),
        "min_cost": round(float(series.min()), 2),
        "max_cost": round(float(series.max()), 2),
    }


def compute_descriptive_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculate overall and per-provider descriptive statistics for cost."""
    overall = _summary_metrics(df["cost"])
    by_provider = {
        str(provider): _summary_metrics(group["cost"])
        for provider, group in df.groupby("cloud_provider", sort=True)
    }

    return {
        "currency": str(df["currency"].iloc[0]),
        "date_range": {
            "start": df["billing_date"].min().strftime("%Y-%m-%d"),
            "end": df["billing_date"].max().strftime("%Y-%m-%d"),
        },
        "overall": overall,
        "by_provider": by_provider,
    }


def analyze_by_provider(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate total expenditure and descriptive metrics by cloud provider."""
    total_spend = float(df["cost"].sum())
    grouped = (
        df.groupby("cloud_provider", as_index=False)
        .agg(
            record_count=("cost", "count"),
            total_cost=("cost", "sum"),
            mean_cost=("cost", "mean"),
            median_cost=("cost", "median"),
            min_cost=("cost", "min"),
            max_cost=("cost", "max"),
        )
        .sort_values("total_cost", ascending=False)
        .reset_index(drop=True)
    )
    grouped["cost_share_pct"] = (
        (grouped["total_cost"] / total_spend) * 100.0 if total_spend > 0 else 0.0
    )
    return grouped.round(2)


def analyze_by_service(
    df: pd.DataFrame,
    top_n: Optional[int] = None,
) -> pd.DataFrame:
    """Aggregate cloud expenditure by provider and service name."""
    total_spend = float(df["cost"].sum())
    grouped = (
        df.groupby(["cloud_provider", "service_name"], as_index=False)
        .agg(
            record_count=("cost", "count"),
            total_cost=("cost", "sum"),
            mean_cost=("cost", "mean"),
            total_usage=("usage_quantity", "sum"),
        )
        .sort_values("total_cost", ascending=False)
        .reset_index(drop=True)
    )
    grouped["cost_share_pct"] = (
        (grouped["total_cost"] / total_spend) * 100.0 if total_spend > 0 else 0.0
    )
    grouped = grouped.round(2)
    return grouped.head(top_n).reset_index(drop=True) if top_n else grouped


def analyze_by_region(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate expenditure by cloud provider and region when available."""
    if "region" not in df.columns or df["region"].dropna().empty:
        return pd.DataFrame()

    total_spend = float(df["cost"].sum())
    grouped = (
        df.groupby(["cloud_provider", "region"], as_index=False)
        .agg(
            record_count=("cost", "count"),
            total_cost=("cost", "sum"),
            mean_cost=("cost", "mean"),
        )
        .sort_values("total_cost", ascending=False)
        .reset_index(drop=True)
    )
    grouped["cost_share_pct"] = (
        (grouped["total_cost"] / total_spend) * 100.0 if total_spend > 0 else 0.0
    )
    return grouped.round(2)


def analyze_monthly_trends(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly expenditure by provider across available months."""
    if "billing_month" not in df.columns:
        working = df.copy()
        working["billing_month"] = pd.to_datetime(
            working["billing_date"]
        ).dt.strftime("%Y-%m")
    else:
        working = df

    monthly = (
        working.groupby(["billing_month", "cloud_provider"], as_index=False)
        .agg(
            record_count=("cost", "count"),
            total_cost=("cost", "sum"),
        )
        .sort_values(["billing_month", "cloud_provider"])
        .reset_index(drop=True)
    )
    return monthly.round(2)


def _chart_provider_comparison(
    provider_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a Matplotlib bar chart comparing AWS and Azure total expenditure."""
    fig, ax = plt.subplots(figsize=(8, 5))
    colors = [
        PROVIDER_COLORS.get(p, "#4C78A8") for p in provider_df["cloud_provider"]
    ]
    bars = ax.bar(
        provider_df["cloud_provider"],
        provider_df["total_cost"],
        color=colors,
        width=0.5,
    )

    for bar, (_, row) in zip(bars, provider_df.iterrows()):
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height + max(provider_df["total_cost"]) * 0.02,
            f"${height:,.2f} ({row['cost_share_pct']:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )

    ax.set_title(
        "Cloud Provider Cost Comparison (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Cloud Provider", fontsize=11)
    ax.set_ylabel("Total Cost (USD)", fontsize=11)
    ax.set_ylim(0, max(provider_df["total_cost"]) * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _chart_service_distribution(
    service_df: pd.DataFrame,
    output_path: Path,
    title: str,
) -> Path:
    """Save a horizontal bar chart of cloud cost by service and provider."""
    plot_df = service_df.sort_values("total_cost", ascending=True).copy()
    labels = [
        f"{row['service_name']} ({row['cloud_provider']})"
        for _, row in plot_df.iterrows()
    ]
    colors = [
        PROVIDER_COLORS.get(p, "#4C78A8") for p in plot_df["cloud_provider"]
    ]

    fig_height = max(4.5, len(plot_df) * 0.55)
    fig, ax = plt.subplots(figsize=(10, fig_height))
    bars = ax.barh(labels, plot_df["total_cost"], color=colors)

    max_val = max(plot_df["total_cost"]) if not plot_df.empty else 1.0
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
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Total Cost (USD)", fontsize=11)
    ax.set_ylabel("Cloud Service", fontsize=11)
    ax.set_xlim(0, max_val * 1.25)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _chart_monthly_trend(
    monthly_df: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Save a Matplotlib line chart showing monthly expenditure trends."""
    pivot_df = (
        monthly_df.pivot(
            index="billing_month", columns="cloud_provider", values="total_cost"
        )
        .fillna(0.0)
        .sort_index()
    )
    pivot_df["Combined Total"] = pivot_df.sum(axis=1)

    fig, ax = plt.subplots(figsize=(9, 5))
    for col in pivot_df.columns:
        color = PROVIDER_COLORS.get(col, "#2CA02C")
        linestyle = "--" if col == "Combined Total" else "-"
        ax.plot(
            pivot_df.index,
            pivot_df[col],
            marker="o",
            linewidth=2.2,
            linestyle=linestyle,
            color=color,
            label=col,
        )
        for month, value in zip(pivot_df.index, pivot_df[col]):
            ax.annotate(
                f"${value:,.2f}",
                (month, value),
                textcoords="offset points",
                xytext=(0, 8),
                ha="center",
                fontsize=9,
            )

    ax.set_title(
        "Monthly Cloud Expenditure Trend (Synthetic Sample Data)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Billing Month", fontsize=11)
    ax.set_ylabel("Total Cost (USD)", fontsize=11)
    max_y = float(pivot_df.values.max()) if not pivot_df.empty else 100.0
    ax.set_ylim(0, max_y * 1.18)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(title="Series")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def create_matplotlib_charts(
    provider_df: pd.DataFrame,
    service_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    figures_dir: Path,
    top_n: int = 5,
) -> Dict[str, Path]:
    """Generate and save all four Matplotlib PNG charts."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    top_services_df = service_df.head(top_n).copy()

    return {
        "provider_comparison_png": _chart_provider_comparison(
            provider_df, figures_dir / "provider_cost_comparison.png"
        ),
        "service_distribution_png": _chart_service_distribution(
            service_df,
            figures_dir / "service_cost_distribution.png",
            title="Service-Wise Cost Distribution (Synthetic Sample Data)",
        ),
        "monthly_trend_png": _chart_monthly_trend(
            monthly_df, figures_dir / "monthly_expenditure_trend.png"
        ),
        "top_services_png": _chart_service_distribution(
            top_services_df,
            figures_dir / "top_services_by_expenditure.png",
            title=f"Top {len(top_services_df)} Cloud Services by Expenditure (Synthetic Sample Data)",
        ),
    }


def create_plotly_charts(
    provider_df: pd.DataFrame,
    service_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    interactive_dir: Path,
    top_n: int = 5,
) -> Dict[str, Path]:
    """Generate and save interactive Plotly HTML charts."""
    interactive_dir.mkdir(parents=True, exist_ok=True)

    fig_provider = px.bar(
        provider_df,
        x="cloud_provider",
        y="total_cost",
        color="cloud_provider",
        color_discrete_map=PROVIDER_COLORS,
        text="total_cost",
        title="Cloud Provider Cost Comparison (Synthetic Sample Data)",
        labels={"cloud_provider": "Cloud Provider", "total_cost": "Total Cost (USD)"},
    )
    fig_provider.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    provider_html = interactive_dir / "provider_cost_comparison.html"
    fig_provider.write_html(str(provider_html), include_plotlyjs="cdn")

    service_sorted = service_df.sort_values("total_cost", ascending=True).copy()
    service_sorted["service_label"] = (
        service_sorted["service_name"] + " (" + service_sorted["cloud_provider"] + ")"
    )
    fig_service = px.bar(
        service_sorted,
        x="total_cost",
        y="service_label",
        color="cloud_provider",
        orientation="h",
        color_discrete_map=PROVIDER_COLORS,
        text="total_cost",
        title="Service-Wise Cost Distribution (Synthetic Sample Data)",
        labels={
            "total_cost": "Total Cost (USD)",
            "service_label": "Cloud Service",
            "cloud_provider": "Provider",
        },
    )
    fig_service.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    service_html = interactive_dir / "service_cost_distribution.html"
    fig_service.write_html(str(service_html), include_plotlyjs="cdn")

    fig_monthly = px.line(
        monthly_df,
        x="billing_month",
        y="total_cost",
        color="cloud_provider",
        markers=True,
        color_discrete_map=PROVIDER_COLORS,
        title="Monthly Cloud Expenditure Trend (Synthetic Sample Data)",
        labels={
            "billing_month": "Billing Month",
            "total_cost": "Total Cost (USD)",
            "cloud_provider": "Provider",
        },
    )
    monthly_html = interactive_dir / "monthly_expenditure_trend.html"
    fig_monthly.write_html(str(monthly_html), include_plotlyjs="cdn")

    top_df = service_df.head(top_n).sort_values("total_cost", ascending=True).copy()
    top_df["service_label"] = (
        top_df["service_name"] + " (" + top_df["cloud_provider"] + ")"
    )
    fig_top = px.bar(
        top_df,
        x="total_cost",
        y="service_label",
        color="cloud_provider",
        orientation="h",
        color_discrete_map=PROVIDER_COLORS,
        text="total_cost",
        title=f"Top {len(top_df)} Cloud Services by Expenditure (Synthetic Sample Data)",
        labels={
            "total_cost": "Total Cost (USD)",
            "service_label": "Cloud Service",
            "cloud_provider": "Provider",
        },
    )
    fig_top.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    top_html = interactive_dir / "top_services_by_expenditure.html"
    fig_top.write_html(str(top_html), include_plotlyjs="cdn")

    return {
        "provider_comparison_html": provider_html,
        "service_distribution_html": service_html,
        "monthly_trend_html": monthly_html,
        "top_services_html": top_html,
    }


def _df_to_markdown_table(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub-flavored Markdown table without extra deps."""
    if df.empty:
        return "_No records available._"

    headers = [str(col) for col in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        values = [str(row[col]) for col in df.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def _render_eda_markdown(
    stats: Dict[str, Any],
    provider_df: pd.DataFrame,
    service_df: pd.DataFrame,
    region_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
) -> str:
    """Build a clear, factual Markdown EDA report grounded in computed results."""
    overall = stats["overall"]
    top_service = service_df.iloc[0]
    top_provider = provider_df.iloc[0]
    second_provider = provider_df.iloc[1] if len(provider_df) > 1 else None

    monthly_totals = (
        monthly_df.groupby("billing_month", as_index=False)["total_cost"]
        .sum()
        .round(2)
        .sort_values("billing_month")
    )

    lines = [
        "# FinOpsFlow Day 6 – Exploratory Data Analysis (EDA) Report",
        "",
        "> [!IMPORTANT]",
        "> **Synthetic Data Notice:** All figures in this report are calculated from FinOpsFlow's synthetic sample datasets (`aws_billing_sample.csv` and `azure_billing_sample.csv`) and do **not** represent real AWS or Microsoft Azure customer expenditure.",
        "",
        "## 1. Dataset Overview & Descriptive Statistics",
        "",
        f"- **Valid Records Analyzed:** {overall['record_count']}",
        f"- **Date Range:** {stats['date_range']['start']} to {stats['date_range']['end']}",
        f"- **Currency:** {stats['currency']}",
        f"- **Combined Total Expenditure:** ${overall['total_cost']:,.2f}",
        f"- **Mean Line-Item Cost:** ${overall['mean_cost']:,.2f}",
        f"- **Median Line-Item Cost:** ${overall['median_cost']:,.2f}",
        f"- **Minimum Line-Item Cost:** ${overall['min_cost']:,.2f}",
        f"- **Maximum Line-Item Cost:** ${overall['max_cost']:,.2f}",
        "",
        "## 2. Cloud Provider Cost Comparison (AWS vs Azure)",
        "",
        _df_to_markdown_table(provider_df),
        "",
        "## 3. Service-Wise Cloud Expenditure",
        "",
        _df_to_markdown_table(service_df),
        "",
        "## 4. Expenditure by Region",
        "",
        _df_to_markdown_table(region_df),
        "",
        "## 5. Monthly Expenditure Trends",
        "",
        _df_to_markdown_table(monthly_df),
        "",
        "### Combined Monthly Totals",
        "",
        _df_to_markdown_table(monthly_totals),
        "",
        "## 6. Key Observations (From Synthetic Sample Data)",
        "",
        f"1. **Provider Split:** {top_provider['cloud_provider']} accounts for **${top_provider['total_cost']:,.2f}** ({top_provider['cost_share_pct']:.2f}%) of total sample expenditure"
        + (
            f", compared to {second_provider['cloud_provider']} at **${second_provider['total_cost']:,.2f}** ({second_provider['cost_share_pct']:.2f}%)."
            if second_provider is not None
            else "."
        ),
        f"2. **Highest-Cost Service:** `{top_service['service_name']}` ({top_service['cloud_provider']}) has the highest cumulative spend at **${top_service['total_cost']:,.2f}** ({top_service['cost_share_pct']:.2f}% of total spend).",
        f"3. **Line-Item Cost Spread:** Across all {overall['record_count']} records, line-item costs range from **${overall['min_cost']:,.2f}** to **${overall['max_cost']:,.2f}** (mean **${overall['mean_cost']:,.2f}**, median **${overall['median_cost']:,.2f}**).",
        "4. **Monthly Progression:** Combined monthly sample spend across the three available months moves from "
        + ", ".join(
            f"{row['billing_month']} (${row['total_cost']:,.2f})"
            for _, row in monthly_totals.iterrows()
        )
        + ".",
        "",
        "## 7. Saved Visualizations",
        "",
        "- Static Matplotlib Charts (`reports/figures/`):",
        "  - `reports/figures/provider_cost_comparison.png`",
        "  - `reports/figures/service_cost_distribution.png`",
        "  - `reports/figures/monthly_expenditure_trend.png`",
        "  - `reports/figures/top_services_by_expenditure.png`",
        "- Interactive Plotly Charts (`reports/interactive/`):",
        "  - `reports/interactive/provider_cost_comparison.html`",
        "  - `reports/interactive/service_cost_distribution.html`",
        "  - `reports/interactive/monthly_expenditure_trend.html`",
        "  - `reports/interactive/top_services_by_expenditure.html`",
        "",
    ]
    return "\n".join(lines)


def save_eda_outputs(
    stats: Dict[str, Any],
    provider_df: pd.DataFrame,
    service_df: pd.DataFrame,
    region_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    output_dir: Path,
) -> Dict[str, Path]:
    """Write ``eda_summary.json`` and ``eda_report.md`` to ``reports/``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "eda_summary.json"
    md_path = output_dir / "eda_report.md"

    payload = {
        "data_notice": "Synthetic sample data for development/testing only.",
        "descriptive_stats": stats,
        "by_provider": provider_df.to_dict(orient="records"),
        "by_service": service_df.to_dict(orient="records"),
        "by_region": region_df.to_dict(orient="records"),
        "monthly_trends": monthly_df.to_dict(orient="records"),
    }
    with json_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    md_content = _render_eda_markdown(
        stats=stats,
        provider_df=provider_df,
        service_df=service_df,
        region_df=region_df,
        monthly_df=monthly_df,
    )
    md_path.write_text(md_content, encoding="utf-8")

    return {"eda_summary_json": json_path, "eda_report_md": md_path}


def run_eda_pipeline(
    input_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
    top_n: int = 5,
) -> Tuple[Dict[str, Any], Dict[str, Path]]:
    """Run the complete Day 6 EDA workflow and save charts and reports."""
    reports_dir = (
        Path(output_dir)
        if output_dir is not None
        else get_reports_dir(config_path=config_path)
    )
    valid_df = load_validated_billing(
        input_path=input_path, config_path=config_path
    )

    stats = compute_descriptive_stats(valid_df)
    provider_df = analyze_by_provider(valid_df)
    service_df = analyze_by_service(valid_df)
    region_df = analyze_by_region(valid_df)
    monthly_df = analyze_monthly_trends(valid_df)

    mpl_paths = create_matplotlib_charts(
        provider_df=provider_df,
        service_df=service_df,
        monthly_df=monthly_df,
        figures_dir=reports_dir / "figures",
        top_n=top_n,
    )
    plotly_paths = create_plotly_charts(
        provider_df=provider_df,
        service_df=service_df,
        monthly_df=monthly_df,
        interactive_dir=reports_dir / "interactive",
        top_n=top_n,
    )
    report_paths = save_eda_outputs(
        stats=stats,
        provider_df=provider_df,
        service_df=service_df,
        region_df=region_df,
        monthly_df=monthly_df,
        output_dir=reports_dir,
    )

    results = {
        "stats": stats,
        "provider_df": provider_df,
        "service_df": service_df,
        "region_df": region_df,
        "monthly_df": monthly_df,
    }
    saved_paths = {**mpl_paths, **plotly_paths, **report_paths}
    return results, saved_paths


if __name__ == "__main__":
    eda_results, generated_paths = run_eda_pipeline()
    print("=== FinOpsFlow Day 6 EDA Summary (Synthetic Sample Data) ===")
    print("Overall stats:", eda_results["stats"]["overall"])
    print("\nProvider Comparison:")
    print(eda_results["provider_df"].to_string(index=False))
    print("\nTop 5 Services:")
    print(eda_results["service_df"].head(5).to_string(index=False))
    print("\nRegion Breakdown:")
    print(eda_results["region_df"].to_string(index=False))
    print("\nMonthly Trends:")
    print(eda_results["monthly_df"].to_string(index=False))
    print("\nSaved files:")
    for key, file_path in generated_paths.items():
        print(f"  - {key}: {file_path}")
