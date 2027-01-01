"""FinOpsFlow Interactive Streamlit Dashboard (Day 9).

Run locally from the project root:
    streamlit run dashboard/app.py
"""

from pathlib import Path
import sys

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.charts import (
    build_cost_per_premium_chart,
    build_expenditure_distribution_chart,
    build_monthly_trend_chart,
    build_provider_comparison_chart,
    build_service_expenditure_chart,
    build_top_services_chart,
)
from dashboard.data_loader import (
    apply_billing_filters,
    compute_dashboard_metrics,
    get_filter_options,
    load_dashboard_datasets,
)


st.set_page_config(
    page_title="FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_sidebar_filters(options: dict) -> tuple:
    """Render sidebar filter controls for available dataset dimensions."""
    st.sidebar.header("Dashboard Filters")
    st.sidebar.caption("Filter charts and KPIs across available dimensions.")

    selected_providers = None
    if options["providers"]:
        selected_providers = st.sidebar.multiselect(
            "Cloud Provider",
            options=options["providers"],
            default=options["providers"],
        )
    else:
        st.sidebar.info("Cloud provider field unavailable in dataset.")

    selected_periods = None
    if options["periods"]:
        selected_periods = st.sidebar.multiselect(
            "Billing Period",
            options=options["periods"],
            default=options["periods"],
        )
    else:
        st.sidebar.info("Billing period field unavailable in dataset.")

    selected_services = None
    if options["services"]:
        selected_services = st.sidebar.multiselect(
            "Cloud Service",
            options=options["services"],
            default=options["services"],
        )
    else:
        st.sidebar.info("Cloud service field unavailable in dataset.")

    selected_regions = None
    if options["regions"]:
        selected_regions = st.sidebar.multiselect(
            "Region",
            options=options["regions"],
            default=options["regions"],
        )
    else:
        st.sidebar.info("Region field unavailable in dataset.")

    max_services = max(3, len(options["services"])) if options["services"] else 5
    top_n = st.sidebar.slider(
        "Top N Services",
        min_value=3,
        max_value=max_services,
        value=min(5, max_services),
    )

    return (
        selected_providers,
        selected_periods,
        selected_services,
        selected_regions,
        top_n,
    )


def _render_kpi_cards(metrics: dict) -> None:
    """Display the five executive FinOps KPI cards."""
    currency = metrics["currency"]
    aws = metrics["aws"]
    azure = metrics["azure"]
    premium_users = metrics["total_premium_users"]
    cpp = metrics["cost_per_premium_user"]

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric(
        label=f"Total Cloud Expenditure ({currency})",
        value=f"${metrics['total_cost']:,.2f}",
    )
    col2.metric(
        label=f"AWS Expenditure ({currency})",
        value=f"${aws['total_cost']:,.2f}",
        delta=f"{aws['share_pct']:.1f}% of spend",
        delta_color="off",
    )
    col3.metric(
        label=f"Azure Expenditure ({currency})",
        value=f"${azure['total_cost']:,.2f}",
        delta=f"{azure['share_pct']:.1f}% of spend",
        delta_color="off",
    )
    col4.metric(
        label="Total Premium Users",
        value=f"{premium_users:,}" if premium_users is not None else "N/A",
        delta="User-months (period total)" if premium_users is not None else "Unavailable",
        delta_color="off",
    )
    col5.metric(
        label=f"Cost per Premium User ({currency})",
        value=f"${cpp:,.2f}" if cpp is not None else "N/A",
        delta="Filtered spend / premium users" if cpp is not None else "Unavailable",
        delta_color="off",
    )


def main() -> None:
    """Render the FinOpsFlow Streamlit dashboard."""
    st.title("FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine")
    st.caption(
        "Multi-cloud expenditure analytics and unit economics overview | "
        "Infotact Solutions Data Analytics Internship"
    )
    st.info(
        "Synthetic Sample Data Notice: This dashboard currently uses synthetic "
        "development datasets (`data/processed/cleaned_billing.parquet` and "
        "`data/raw/user_activity_sample.csv`). It is not connected to live AWS "
        "or Microsoft Azure billing accounts."
    )

    bundle = load_dashboard_datasets()
    if bundle.billing_error or bundle.billing_df is None:
        st.error(
            f"Unable to load validated billing dataset: {bundle.billing_error}"
        )
        st.code(
            "python -m src.data_integration\npython -m src.data_cleaning",
            language="powershell",
        )
        st.stop()

    if bundle.user_error:
        st.warning(
            f"User activity dataset notice: {bundle.user_error} "
            "Cloud cost charts remain available, while unit economics metrics show N/A."
        )

    options = get_filter_options(bundle.billing_df)
    (
        selected_providers,
        selected_periods,
        selected_services,
        selected_regions,
        top_n,
    ) = _render_sidebar_filters(options)

    filtered_df = apply_billing_filters(
        bundle.billing_df,
        providers=selected_providers,
        periods=selected_periods,
        services=selected_services,
        regions=selected_regions,
    )

    if filtered_df.empty:
        st.warning(
            "No billing records match the currently selected filters. "
            "Please broaden at least one filter in the sidebar."
        )
        st.stop()

    metrics = compute_dashboard_metrics(
        filtered_df=filtered_df,
        user_df=bundle.user_df,
        currency=bundle.currency,
        top_n=top_n,
    )

    st.subheader("Key Performance Indicators (KPIs)")
    _render_kpi_cards(metrics)
    st.divider()

    # Row 1: Provider comparison and expenditure distribution
    row1_left, row1_right = st.columns(2)
    with row1_left:
        st.plotly_chart(
            build_provider_comparison_chart(
                metrics["provider_table"], currency=metrics["currency"]
            ),
            use_container_width=True,
        )
    with row1_right:
        st.plotly_chart(
            build_expenditure_distribution_chart(
                metrics["service_df"], currency=metrics["currency"]
            ),
            use_container_width=True,
        )

    # Row 2: Monthly expenditure trend and Cost per Premium User trend
    row2_left, row2_right = st.columns(2)
    with row2_left:
        st.plotly_chart(
            build_monthly_trend_chart(
                metrics["period_df"], currency=metrics["currency"]
            ),
            use_container_width=True,
        )
    with row2_right:
        unit_df = metrics["unit_df"]
        if unit_df is not None and not unit_df.dropna(subset=["cost_per_premium_user"]).empty:
            st.plotly_chart(
                build_cost_per_premium_chart(
                    unit_df, currency=metrics["currency"]
                ),
                use_container_width=True,
            )
            st.caption(
                "Note: User counts are period-level platform totals matched to the "
                "selected billing periods."
            )
        else:
            st.subheader("Cost per Premium User Trend")
            st.info(
                metrics.get("unit_error")
                or "Cost per Premium User trend is unavailable for the selected filters."
            )

    # Row 3: Service-wise expenditure and Top expensive services
    row3_left, row3_right = st.columns(2)
    with row3_left:
        st.plotly_chart(
            build_service_expenditure_chart(
                metrics["service_df"], currency=metrics["currency"]
            ),
            use_container_width=True,
        )
    with row3_right:
        st.plotly_chart(
            build_top_services_chart(
                metrics["top_services_df"], currency=metrics["currency"]
            ),
            use_container_width=True,
        )

    st.divider()
    st.subheader("Calculated Business Insights")
    if metrics["insights"]:
        for item in metrics["insights"]:
            # Escape literal '$' so Streamlit does not treat paired dollar signs as LaTeX math.
            st.markdown(f"- {item.replace('$', r'\$')}")
    else:
        st.info("No calculated insights available for the current selection.")

    st.divider()
    st.subheader("Data Summary")
    sum_col1, sum_col2, sum_col3, sum_col4 = st.columns(4)
    sum_col1.metric("Filtered Records", len(filtered_df))
    sum_col2.metric("Distinct Services", int(filtered_df["service_name"].nunique()))
    sum_col3.metric(
        "Distinct Regions",
        int(filtered_df["region"].nunique()) if "region" in filtered_df.columns else 0,
    )
    sum_col4.metric(
        "Date Coverage",
        f"{filtered_df['billing_date'].min().strftime('%Y-%m-%d')} to "
        f"{filtered_df['billing_date'].max().strftime('%Y-%m-%d')}",
    )

    tab_billing, tab_services, tab_unit = st.tabs(
        ["Filtered Billing Records", "Service Contributions", "Unit Economics"]
    )
    with tab_billing:
        display_billing = filtered_df.copy()
        display_billing["billing_date"] = display_billing["billing_date"].dt.strftime(
            "%Y-%m-%d"
        )
        st.dataframe(display_billing, use_container_width=True, hide_index=True)
    with tab_services:
        st.dataframe(
            metrics["service_df"], use_container_width=True, hide_index=True
        )
    with tab_unit:
        if metrics["unit_df"] is not None:
            st.dataframe(
                metrics["unit_df"], use_container_width=True, hide_index=True
            )
        else:
            st.info("Unit economics table unavailable because user activity data is missing.")


if __name__ == "__main__":
    main()
