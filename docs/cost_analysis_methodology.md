# FinOpsFlow Day 7 – Cloud Cost Analysis Methodology & Limitations

## 1. Purpose

Implemented in [`src/cost_analysis.py`](../src/cost_analysis.py), the cloud cost analysis module quantifies where sample expenditure occurs across **AWS** and **Microsoft Azure** by provider, service, region, and billing period, while surfacing significant period-over-period cost shifts for review.

## 2. Analytical Metrics Implemented

1. **Total & Provider-Wise Expenditure:**
   - Total combined cost (`calculate_total_expenditure`)
   - Separate AWS and Azure expenditure totals, record counts, percentage shares, mean, median, min, and max (`calculate_provider_expenditure`, `compare_providers`)
2. **Service-Wise Contribution & Pareto Ranking:**
   - Ranks services from highest to lowest cost (`calculate_service_contributions`)
   - Computes each service's percentage share (`cost_share_pct`) and running total (`cumulative_share_pct`)
   - Identifies the highest-cost services overall and per provider (`identify_highest_cost_services`)
3. **Region-Wise & Period-Wise Breakdowns:**
   - Reuses `analyze_by_region()` and builds period-level AWS vs. Azure comparisons with month-over-month dollar (`mom_change`) and percentage (`mom_change_pct`) shifts (`analyze_period_expenditure`)
4. **Unusual Cost Change Review:**
   - Evaluates consecutive monthly percentage changes per `(cloud_provider, service_name)` against a configurable threshold (default `±25.0%`) in `detect_unusual_cost_changes`
   - Changes exceeding the threshold are **flagged for investigation**, never assumed to be errors automatically

## 3. Limitations & Guardrails

- **Synthetic Sample Data:** All calculations reflect synthetic sample billing files (`36` records) and do not represent real AWS or Azure customer spend.
- **Currency Consistency Enforced:** Cost functions reject mixed currencies (`_ensure_consistent_currency`) rather than combining different currencies without documented FX rates.
- **Short Historical Window:** Only three billing months (`2026-10` to `2026-12`, with December records ending `2026-12-11`) are available, which supports month-over-month comparisons but is too short for seasonality or statistical anomaly models.
- **No Speculative Cost-Saving Claims:** Without utilization telemetry or unit-economics user counts, no fabricated savings recommendations are generated.
