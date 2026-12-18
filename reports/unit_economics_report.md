# FinOpsFlow Day 8 – Unit Economics & Cost per Premium User Report

> [!IMPORTANT]
> **Synthetic Data Notice:** Both cloud billing figures and user counts (`user_activity_sample.csv`) are **synthetic sample datasets** created for development and testing. They do not represent real Infotact or customer metrics.

## 1. Key Formula & Summary

`Cost per Premium User = Total Cloud Cost / Number of Premium Users`

- **Currency:** USD
- **Billing Periods Analyzed:** 3 (2026-10, 2026-11, 2026-12)
- **Combined Cloud Expenditure:** $1,687.43
- **Cumulative Premium User-Months:** 640
- **Cumulative Active User-Months:** 4,070
- **Blended Cost per Premium User-Month:** $2.64
- **Average Monthly Cost per Premium User:** $2.67
- **Blended Cost per Active User-Month:** $0.41
- **Average Monthly Cost per Active User:** $0.42

## 2. Monthly Unit Economics Breakdown

| billing_month | total_cost | total_active_users | premium_users | cost_per_premium_user | cost_per_active_user | premium_user_share_pct | mom_cost_per_premium_pct | unit_economics_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10 | 538.65 | 1200.0 | 180.0 | 2.99 | 0.45 | 15.0 | nan | valid |
| 2026-11 | 558.62 | 1350.0 | 210.0 | 2.66 | 0.41 | 15.56 | -11.04 | valid |
| 2026-12 | 590.16 | 1520.0 | 250.0 | 2.36 | 0.39 | 16.45 | -11.28 | valid |

## 3. Calculation Examples (Synthetic Sample Data)

- **2026-10:** `$538.65 / 180 premium users = $2.99` per premium user (and `$538.65 / 1200 active users = $0.45` per active user).
- **2026-11:** `$558.62 / 210 premium users = $2.66` per premium user (and `$558.62 / 1350 active users = $0.41` per active user).
- **2026-12:** `$590.16 / 250 premium users = $2.36` per premium user (and `$590.16 / 1520 active users = $0.39` per active user).

## 4. Assumptions & Edge-Case Handling

1. **Period Alignment:** Cloud billing rows are aggregated to `YYYY-MM` and inner-joined with `user_activity_sample.csv` on matching billing periods.
2. **Zero or Missing User Counts:** `safe_divide_metric()` returns `None`/`NaN` whenever `premium_users` or `total_active_users` is `0` or missing, preventing `ZeroDivisionError` or `inf` values and marking `unit_economics_status` explicitly.
3. **User-Months Interpretation:** Monthly user counts across multiple months represent monthly active/premium user-months (`user-months`), not deduplicated multi-month unique users.
4. **Shared Infrastructure Assumption:** Total AWS + Azure cloud spend is divided across total active or premium users because resource-level tenant attribution tags are not present in the sample data.
