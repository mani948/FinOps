"""Interactive Plotly chart builders for the FinOpsFlow Streamlit dashboard."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.eda_analysis import PROVIDER_COLORS


def build_provider_comparison_chart(
    provider_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a bar chart comparing AWS and Azure cloud expenditure."""
    fig = px.bar(
        provider_df,
        x="cloud_provider",
        y="total_cost",
        color="cloud_provider",
        color_discrete_map=PROVIDER_COLORS,
        text="total_cost",
        hover_data=["record_count", "cost_share_pct", "mean_cost"],
        title="AWS vs. Azure Cost Comparison (Synthetic Sample)",
        labels={
            "cloud_provider": "Cloud Provider",
            "total_cost": f"Total Cost ({currency})",
            "cost_share_pct": "Share (%)",
            "record_count": "Records",
            "mean_cost": f"Mean Cost ({currency})",
        },
    )
    fig.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    max_val = float(provider_df["total_cost"].max()) if not provider_df.empty else 100.0
    fig.update_layout(
        height=380,
        margin=dict(t=55, b=40, l=45, r=20),
        legend_title_text="Provider",
        yaxis=dict(rangemode="tozero", range=[0, max_val * 1.18]),
    )
    return fig


def build_expenditure_distribution_chart(
    service_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a donut chart showing cloud expenditure distribution by service."""
    plot_df = service_df.copy()
    plot_df["service_label"] = (
        plot_df["service_name"] + " (" + plot_df["cloud_provider"] + ")"
    )
    fig = px.pie(
        plot_df,
        names="service_label",
        values="total_cost",
        hole=0.45,
        title=f"Cloud Expenditure Distribution by Service ({currency}, Synthetic Sample)",
        labels={
            "service_label": "Cloud Service",
            "total_cost": f"Total Cost ({currency})",
        },
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent",
        hovertemplate="%{label}<br>Cost: $%{value:,.2f}<br>Share: %{percent}<extra></extra>",
    )
    fig.update_layout(
        height=380,
        margin=dict(t=55, b=20, l=20, r=20),
        legend_title_text="Cloud Service",
    )
    return fig


def build_monthly_trend_chart(
    period_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a line chart showing monthly AWS, Azure, and total spend trends."""
    melted = period_df[["billing_month", "aws_cost", "azure_cost", "total_cost"]].melt(
        id_vars=["billing_month"],
        value_vars=["aws_cost", "azure_cost", "total_cost"],
        var_name="series_key",
        value_name="monthly_spend",
    )
    label_map = {
        "aws_cost": "AWS",
        "azure_cost": "Azure",
        "total_cost": "Combined Total",
    }
    color_map = {
        "AWS": PROVIDER_COLORS["AWS"],
        "Azure": PROVIDER_COLORS["Azure"],
        "Combined Total": "#2CA02C",
    }
    melted["Series"] = melted["series_key"].map(label_map)

    fig = px.line(
        melted,
        x="billing_month",
        y="monthly_spend",
        color="Series",
        markers=True,
        color_discrete_map=color_map,
        title="Monthly Cloud Expenditure Trend (Synthetic Sample)",
        labels={
            "billing_month": "Billing Period",
            "monthly_spend": f"Expenditure ({currency})",
        },
    )
    fig.update_traces(
        hovertemplate="%{fullData.name}<br>Period: %{x}<br>Cost: $%{y:,.2f}<extra></extra>"
    )
    max_val = float(melted["monthly_spend"].max()) if not melted.empty else 100.0
    fig.update_layout(
        height=380,
        margin=dict(t=55, b=40, l=45, r=20),
        legend_title_text="Series",
        xaxis=dict(type="category"),
        yaxis=dict(rangemode="tozero", range=[0, max_val * 1.18]),
    )
    return fig


def build_cost_per_premium_chart(
    unit_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a line chart of Cost per Premium User across billing periods."""
    plot_df = unit_df.dropna(subset=["cost_per_premium_user"]).copy()
    fig = px.line(
        plot_df,
        x="billing_month",
        y="cost_per_premium_user",
        markers=True,
        hover_data=["total_cost", "premium_users", "cost_per_active_user"],
        title="Cost per Premium User Trend (Synthetic Sample)",
        labels={
            "billing_month": "Billing Period",
            "cost_per_premium_user": f"Cost per Premium User ({currency})",
            "total_cost": f"Total Cost ({currency})",
            "premium_users": "Premium Users",
            "cost_per_active_user": f"Cost per Active User ({currency})",
        },
    )
    fig.update_traces(line=dict(color="#E45756", width=3), marker=dict(size=8))
    max_cpp = (
        float(plot_df["cost_per_premium_user"].max()) if not plot_df.empty else 5.0
    )
    fig.update_layout(
        height=380,
        margin=dict(t=55, b=40, l=45, r=20),
        xaxis=dict(type="category"),
        yaxis=dict(rangemode="tozero", range=[0, max_cpp * 1.2]),
    )
    return fig


def build_service_expenditure_chart(
    service_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a horizontal bar chart showing expenditure across all services."""
    plot_df = service_df.sort_values("total_cost", ascending=True).copy()
    plot_df["service_label"] = (
        plot_df["service_name"] + " (" + plot_df["cloud_provider"] + ")"
    )
    fig = px.bar(
        plot_df,
        x="total_cost",
        y="service_label",
        color="cloud_provider",
        orientation="h",
        color_discrete_map=PROVIDER_COLORS,
        text="total_cost",
        hover_data=["cost_share_pct", "record_count"],
        title="Service-Wise Cloud Expenditure (Synthetic Sample)",
        labels={
            "total_cost": f"Total Cost ({currency})",
            "service_label": "Cloud Service",
            "cloud_provider": "Provider",
            "cost_share_pct": "Share (%)",
        },
    )
    fig.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")
    max_svc = float(plot_df["total_cost"].max()) if not plot_df.empty else 100.0
    fig.update_layout(
        height=440,
        margin=dict(t=55, b=75, l=20, r=30),
        xaxis=dict(range=[0, max_svc * 1.32]),
        yaxis=dict(categoryorder="total ascending"),
        legend=dict(
            title_text="Provider",
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="center",
            x=0.5,
        ),
    )
    return fig


def build_top_services_chart(
    top_services_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Create a horizontal bar chart for the highest-cost cloud services."""
    plot_df = top_services_df.sort_values("total_cost", ascending=True).copy()
    plot_df["service_label"] = (
        plot_df["service_name"] + " (" + plot_df["cloud_provider"] + ")"
    )
    fig = px.bar(
        plot_df,
        x="total_cost",
        y="service_label",
        color="cloud_provider",
        orientation="h",
        color_discrete_map=PROVIDER_COLORS,
        text="cost_share_pct",
        hover_data=["total_cost", "cumulative_share_pct"],
        title=f"Top {len(plot_df)} Expensive Cloud Services (Synthetic Sample)",
        labels={
            "total_cost": f"Total Cost ({currency})",
            "service_label": "Cloud Service",
            "cloud_provider": "Provider",
            "cost_share_pct": "Share (%)",
            "cumulative_share_pct": "Cumulative Share (%)",
        },
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    max_top = float(plot_df["total_cost"].max()) if not plot_df.empty else 100.0
    fig.update_layout(
        height=440,
        margin=dict(t=55, b=75, l=20, r=30),
        xaxis=dict(range=[0, max_top * 1.3]),
        yaxis=dict(categoryorder="total ascending"),
        legend=dict(
            title_text="Provider",
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="center",
            x=0.5,
        ),
    )
    return fig
