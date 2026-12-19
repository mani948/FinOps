"""Tests for the FinOpsFlow Day 9 Streamlit dashboard modules and UI."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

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


def test_load_dashboard_datasets_success_and_missing_fallback(tmp_path: Path) -> None:
    """Dashboard loader should load valid datasets and handle missing files safely."""
    bundle = load_dashboard_datasets()
    assert bundle.billing_error is None
    assert bundle.user_error is None
    assert bundle.billing_df is not None and len(bundle.billing_df) == 36
    assert bundle.user_df is not None and len(bundle.user_df) == 3

    missing_bundle = load_dashboard_datasets(
        billing_path=tmp_path / "missing.parquet",
        user_raw_dir=tmp_path,
    )
    assert missing_bundle.billing_df is None
    assert missing_bundle.billing_error is not None
    assert missing_bundle.user_df is None
    assert missing_bundle.user_error is not None


def test_filters_and_kpi_recalculation() -> None:
    """Applying filters should update cost, provider shares, and unit economics."""
    bundle = load_dashboard_datasets()
    assert bundle.billing_df is not None

    options = get_filter_options(bundle.billing_df)
    assert options["providers"] == ["AWS", "Azure"]
    assert options["periods"] == ["2026-10", "2026-11", "2026-12"]

    aws_only = apply_billing_filters(bundle.billing_df, providers=["AWS"])
    aws_metrics = compute_dashboard_metrics(
        aws_only, bundle.user_df, currency=bundle.currency, top_n=4
    )
    assert aws_metrics["total_cost"] == 922.03
    assert aws_metrics["aws"]["total_cost"] == 922.03
    assert aws_metrics["azure"]["total_cost"] == 0.0
    assert len(aws_metrics["top_services_df"]) == 4

    dec_only = apply_billing_filters(bundle.billing_df, periods=["2026-12"])
    dec_metrics = compute_dashboard_metrics(
        dec_only, bundle.user_df, currency=bundle.currency
    )
    assert dec_metrics["total_cost"] == 590.16
    assert dec_metrics["total_premium_users"] == 250
    assert dec_metrics["cost_per_premium_user"] == 2.36

    no_user_metrics = compute_dashboard_metrics(
        bundle.billing_df, user_df=None, currency=bundle.currency
    )
    assert no_user_metrics["total_premium_users"] is None
    assert no_user_metrics["cost_per_premium_user"] is None


def test_plotly_chart_builders_return_valid_figures() -> None:
    """All six dashboard chart builders should produce populated Plotly figures."""
    bundle = load_dashboard_datasets()
    assert bundle.billing_df is not None
    metrics = compute_dashboard_metrics(
        bundle.billing_df, bundle.user_df, currency=bundle.currency, top_n=5
    )

    figs = [
        build_provider_comparison_chart(metrics["provider_table"], "USD"),
        build_expenditure_distribution_chart(metrics["service_df"], "USD"),
        build_monthly_trend_chart(metrics["period_df"], "USD"),
        build_cost_per_premium_chart(metrics["unit_df"], "USD"),
        build_service_expenditure_chart(metrics["service_df"], "USD"),
        build_top_services_chart(metrics["top_services_df"], "USD"),
    ]
    for fig in figs:
        assert len(fig.data) >= 1
        assert fig.layout.title.text


def test_streamlit_app_renders_kpis_and_updates_on_filter() -> None:
    """Streamlit AppTest should render KPIs without error and react to filters."""
    at = AppTest.from_file("dashboard/app.py", default_timeout=20)
    at.run()

    assert not at.exception
    assert at.title[0].value == "FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine"

    metric_values = {m.label: m.value for m in at.metric}
    assert metric_values["Total Cloud Expenditure (USD)"] == "$1,687.43"
    assert metric_values["AWS Expenditure (USD)"] == "$922.03"
    assert metric_values["Azure Expenditure (USD)"] == "$765.40"
    assert metric_values["Total Premium Users"] == "640"
    assert metric_values["Cost per Premium User (USD)"] == "$2.64"

    # Change Cloud Provider filter in sidebar to AWS only and verify reactive update.
    provider_widget = next(
        w for w in at.sidebar.multiselect if w.label == "Cloud Provider"
    )
    provider_widget.select("AWS").unselect("Azure").run()

    assert not at.exception
    updated_values = {m.label: m.value for m in at.metric}
    assert updated_values["Total Cloud Expenditure (USD)"] == "$922.03"
    assert updated_values["Azure Expenditure (USD)"] == "$0.00"
