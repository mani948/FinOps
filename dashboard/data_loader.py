"""Data loading, filtering, KPI, and insight helpers for the Streamlit dashboard.

All financial and unit-economics calculations delegate directly to reusable
modules in ``src/`` without duplicating business logic.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import pandas as pd

from src.cost_analysis import (
    analyze_period_expenditure,
    calculate_provider_expenditure,
    calculate_service_contributions,
    calculate_total_expenditure,
    compare_providers,
    identify_highest_cost_services,
)
from src.data_collection import DEFAULT_CONFIG_PATH, load_config
from src.eda_analysis import analyze_by_region, load_validated_billing
from src.unit_economics import (
    calculate_unit_economics,
    combine_cost_and_user_activity,
    compute_unit_economics_summary,
    load_user_activity,
    safe_divide_metric,
    validate_user_activity,
)


@dataclass
class DashboardDataBundle:
    """Container for loaded billing/user datasets and non-fatal status messages."""

    billing_df: Optional[pd.DataFrame]
    user_df: Optional[pd.DataFrame]
    currency: str
    billing_error: Optional[str] = None
    user_error: Optional[str] = None


def load_dashboard_datasets(
    billing_path: Optional[Union[str, Path]] = None,
    user_raw_dir: Optional[Union[str, Path]] = None,
    config_path: Union[str, Path] = DEFAULT_CONFIG_PATH,
) -> DashboardDataBundle:
    """Load validated billing and user activity datasets with graceful errors."""
    currency = "USD"
    try:
        config = load_config(config_path)
        currency = str(config.get("project", {}).get("currency", "USD"))
    except FileNotFoundError:
        pass

    billing_df: Optional[pd.DataFrame] = None
    billing_error: Optional[str] = None
    try:
        billing_df = load_validated_billing(
            input_path=billing_path, config_path=config_path
        )
        if "currency" in billing_df.columns and not billing_df.empty:
            currency = str(billing_df["currency"].iloc[0])
    except (FileNotFoundError, ValueError, KeyError) as exc:
        billing_error = str(exc)

    user_df: Optional[pd.DataFrame] = None
    user_error: Optional[str] = None
    try:
        raw_user = load_user_activity(
            raw_dir=user_raw_dir, config_path=config_path
        )
        user_df = validate_user_activity(raw_user)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        user_error = str(exc)

    return DashboardDataBundle(
        billing_df=billing_df,
        user_df=user_df,
        currency=currency,
        billing_error=billing_error,
        user_error=user_error,
    )


def get_filter_options(df: pd.DataFrame) -> Dict[str, List[str]]:
    """Extract sorted filter values for supported billing columns."""
    options: Dict[str, List[str]] = {}
    column_map = {
        "providers": "cloud_provider",
        "periods": "billing_month",
        "services": "service_name",
        "regions": "region",
    }
    for key, col in column_map.items():
        if col in df.columns and not df[col].dropna().empty:
            options[key] = sorted(df[col].dropna().astype(str).unique().tolist())
        else:
            options[key] = []
    return options


def apply_billing_filters(
    df: pd.DataFrame,
    providers: Optional[Sequence[str]] = None,
    periods: Optional[Sequence[str]] = None,
    services: Optional[Sequence[str]] = None,
    regions: Optional[Sequence[str]] = None,
) -> pd.DataFrame:
    """Filter billing records by provider, billing period, service, and region."""
    filtered = df.copy()

    if providers is not None and "cloud_provider" in filtered.columns:
        filtered = filtered.loc[
            filtered["cloud_provider"].astype(str).isin(list(providers))
        ]
    if periods is not None and "billing_month" in filtered.columns:
        filtered = filtered.loc[
            filtered["billing_month"].astype(str).isin(list(periods))
        ]
    if services is not None and "service_name" in filtered.columns:
        filtered = filtered.loc[
            filtered["service_name"].astype(str).isin(list(services))
        ]
    if regions is not None and "region" in filtered.columns:
        filtered = filtered.loc[
            filtered["region"].astype(str).isin(list(regions))
        ]

    return filtered.reset_index(drop=True)


def compute_dashboard_metrics(
    filtered_df: pd.DataFrame,
    user_df: Optional[pd.DataFrame],
    currency: str = "USD",
    top_n: int = 5,
) -> Dict[str, Any]:
    """Compute KPI cards, chart tables, and insights using ``src/`` modules."""
    if filtered_df.empty:
        return {"is_empty": True}

    total_cost = calculate_total_expenditure(filtered_df)
    aws_metrics = calculate_provider_expenditure(filtered_df, "AWS")
    azure_metrics = calculate_provider_expenditure(filtered_df, "Azure")
    provider_comparison = compare_providers(filtered_df)
    service_df = calculate_service_contributions(filtered_df)
    top_services = identify_highest_cost_services(service_df, top_n=top_n)
    region_df = analyze_by_region(filtered_df)
    period_df = analyze_period_expenditure(filtered_df)

    unit_df: Optional[pd.DataFrame] = None
    unit_summary: Optional[Dict[str, Any]] = None
    unit_error: Optional[str] = None
    total_premium_users: Optional[int] = None
    cost_per_premium_user: Optional[float] = None

    if user_df is not None and not user_df.empty:
        try:
            merged_df, alignment = combine_cost_and_user_activity(
                period_df, user_df
            )
            unit_df = calculate_unit_economics(merged_df)
            unit_summary = compute_unit_economics_summary(
                unit_df, currency=currency, alignment=alignment
            )
            total_premium_users = unit_summary["total_premium_user_months"]
            cpp = safe_divide_metric(total_cost, total_premium_users)
            cost_per_premium_user = round(cpp, 2) if cpp is not None else None
        except ValueError as exc:
            unit_error = str(exc)
    else:
        unit_error = "User activity dataset is unavailable."

    insights = build_business_insights(
        total_cost=total_cost,
        provider_comparison=provider_comparison,
        service_df=service_df,
        region_df=region_df,
        period_df=period_df,
        unit_df=unit_df,
        cost_per_premium_user=cost_per_premium_user,
        currency=currency,
    )

    return {
        "is_empty": False,
        "currency": currency,
        "total_cost": total_cost,
        "aws": aws_metrics,
        "azure": azure_metrics,
        "provider_table": provider_comparison["provider_table"],
        "service_df": service_df,
        "top_services_df": service_df.head(top_n).copy(),
        "top_services": top_services,
        "region_df": region_df,
        "period_df": period_df,
        "unit_df": unit_df,
        "unit_summary": unit_summary,
        "unit_error": unit_error,
        "total_premium_users": total_premium_users,
        "cost_per_premium_user": cost_per_premium_user,
        "insights": insights,
    }


def build_business_insights(
    total_cost: float,
    provider_comparison: Dict[str, Any],
    service_df: pd.DataFrame,
    region_df: pd.DataFrame,
    period_df: pd.DataFrame,
    unit_df: Optional[pd.DataFrame],
    cost_per_premium_user: Optional[float],
    currency: str = "USD",
) -> List[str]:
    """Generate factual, data-backed bullet insights from calculated metrics."""
    insights: List[str] = []

    provider_table = provider_comparison["provider_table"]
    if not provider_table.empty:
        lead = provider_table.iloc[0]
        insights.append(
            f"**Leading Cloud Provider:** {lead['cloud_provider']} accounts for "
            f"**${lead['total_cost']:,.2f} {currency}** ({lead['cost_share_pct']:.2f}%) "
            f"of the selected expenditure (${total_cost:,.2f} {currency})."
        )

    if not service_df.empty:
        top_svc = service_df.iloc[0]
        insights.append(
            f"**Highest-Cost Service:** `{top_svc['service_name']}` "
            f"({top_svc['cloud_provider']}) represents **${top_svc['total_cost']:,.2f} "
            f"{currency}** ({top_svc['cost_share_pct']:.2f}% of selected spend)."
        )

    if not region_df.empty:
        top_reg = region_df.iloc[0]
        insights.append(
            f"**Top Spending Region:** `{top_reg['region']}` ({top_reg['cloud_provider']}) "
            f"totals **${top_reg['total_cost']:,.2f} {currency}** ({top_reg['cost_share_pct']:.2f}%)."
        )

    if len(period_df) >= 2:
        first_p = period_df.iloc[0]
        last_p = period_df.iloc[-1]
        delta = float(last_p["total_cost"]) - float(first_p["total_cost"])
        pct = (delta / float(first_p["total_cost"]) * 100.0) if first_p["total_cost"] > 0 else 0.0
        direction = "increased" if delta >= 0 else "decreased"
        insights.append(
            f"**Period Spend Movement:** Monthly spend {direction} from "
            f"**${first_p['total_cost']:,.2f}** ({first_p['billing_month']}) to "
            f"**${last_p['total_cost']:,.2f}** ({last_p['billing_month']}), "
            f"a change of **{delta:+,.2f} {currency}** ({pct:+.2f}%)."
        )

    if unit_df is not None and not unit_df.empty and cost_per_premium_user is not None:
        valid_unit = unit_df.dropna(subset=["cost_per_premium_user"])
        if len(valid_unit) >= 2:
            first_u = valid_unit.iloc[0]
            last_u = valid_unit.iloc[-1]
            insights.append(
                f"**Unit Economics Efficiency:** Cost per Premium User moved from "
                f"**${first_u['cost_per_premium_user']:,.2f}** ({first_u['billing_month']}) to "
                f"**${last_u['cost_per_premium_user']:,.2f}** ({last_u['billing_month']}), "
                f"with a blended rate of **${cost_per_premium_user:,.2f} {currency}** across selected periods."
            )
        elif len(valid_unit) == 1:
            only_u = valid_unit.iloc[0]
            insights.append(
                f"**Unit Economics Snapshot:** In {only_u['billing_month']}, "
                f"Cost per Premium User is **${only_u['cost_per_premium_user']:,.2f} {currency}**."
            )

    return insights
