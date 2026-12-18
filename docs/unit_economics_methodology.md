# FinOpsFlow Day 8 – Unit Economics & User Activity Documentation

> [!IMPORTANT]
> **Synthetic Data Notice:** `data/raw/user_activity_sample.csv` is a **synthetic sample dataset** created for FinOpsFlow development and testing. User counts and resulting unit economics metrics do **not** represent real customer figures.

## 1. User Activity Sample Dataset

- **Path:** `data/raw/user_activity_sample.csv`
- **Format:** UTF-8 CSV, 1 row per monthly billing period (`2026-10` to `2026-12`)

| Column | Type | Description |
|---|---|---|
| `billing_period` | String (`YYYY-MM`) | Monthly period matching cloud billing months |
| `total_active_users` | Integer / Numeric | Total synthetic monthly active users |
| `free_users` | Integer / Numeric | Non-premium synthetic monthly active users |
| `premium_users` | Integer / Numeric | Synthetic monthly paying/premium users |
| `user_category` | String | Segment label (`all_tiers`) |
| `data_source` | String | Provenance marker (`synthetic_sample`) |

## 2. Core Unit Economics Formulas

1. **Cost per Premium User**
   $$\text{Cost per Premium User} = \frac{\text{Total Cloud Cost}}{\text{Number of Premium Users}}$$
2. **Cost per Active User**
   $$\text{Cost per Active User} = \frac{\text{Total Cloud Cost}}{\text{Total Active Users}}$$
3. **Premium User Share (%)**
   $$\text{Premium User Share (\%)} = \frac{\text{Number of Premium Users}}{\text{Total Active Users}} \times 100$$

## 3. Assumptions & Edge-Case Rules

- **Safe Division:** `safe_divide_metric()` returns `None` / `NaN` whenever the denominator is `0`, negative, or missing (`NaN`), avoiding `ZeroDivisionError` or `inf` outputs.
- **Period Alignment:** Cloud billing data is aggregated to `YYYY-MM` via `analyze_period_expenditure()` and inner-joined with validated user activity periods.
- **Currency Consistency:** Total cloud cost must be in a single consistent currency (`USD`) before dividing across users.
- **User-Months vs. Unique Multi-Month Users:** Summing monthly user counts across 3 months yields cumulative `user-months` rather than unique deduplicated users across the quarter.
- **Shared Infrastructure Attribution:** Total AWS + Azure expenditure is attributed across total active/premium users in the absence of per-tenant resource tagging.
