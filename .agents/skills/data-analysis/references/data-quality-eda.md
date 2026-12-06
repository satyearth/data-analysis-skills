# Data Quality & Exploratory Data Analysis (EDA)

## Beginner — Source Intake & Cleaning SOP
1. **Inventory & preserve**: Record source path, extraction timestamp, encoding, delimiter, timezone, currency, and license/owner. Never mutate raw source files.
2. **Measurement scales**: Classify columns before computing summaries:
   - *Nominal* (region, SKU) -> counts/mode only; *Ordinal* (tier, NPS bucket) -> median/rank; *Interval* (temperature, dates) -> differences; *Ratio* (revenue, quantity) -> ratios/CAGR.
3. **Preserve identifiers**: Read zip codes, account numbers, and order/customer IDs as strings (`00412` != `412`).
4. **Structured cleaning log**: Log every filter, dedup rule, type cast, and excluded row count (`raw_rows -> valid_rows`).

## Intermediate — Profiling, Missingness & Join Integrity
- **Missingness taxonomy**: Distinguish empty strings, SQL `NULL`, Excel `#N/A`, and sentinel values (`N/A`, `-999`, `TBD`, `unknown`). Classify mechanism before handling:
  - *MCAR* (random loss), *MAR* (depends on observed fields), *MNAR* (depends on unobserved value—bias risk; do not silently drop or mean-impute).
- **Outlier triage**: Flag with IQR (`< Q1 - 1.5*IQR` or `> Q3 + 1.5*IQR`), robust MAD (`|x - median| / (1.4826 * MAD) > 3.5`), or domain bounds (`price < 0` vs valid returns). Investigate data entry errors vs legitimate extremes; **never delete Tukey flags automatically**.
- **Join cardinality & grain proof**: State target grain (`1 row = 1 order line`) before joining. Verify dimension keys are unique (`COUNT(*) = COUNT(DISTINCT key)`) to prevent silent `M:N` row amplification; aggregate child tables before joining to parent grain.
- **Exact money & dates**: Use `Decimal` or integer minor units for money; parse dates with explicit ISO/locale format and declared timezone.

## Advanced — Leakage Prevention & Cross-Tool Reconciliation
- **Leakage discipline**: Fit imputers, encoders, scalers, and outlier caps on training folds only—never on combined train+test datasets.
- **EDA sequence**: Univariate distributions -> missingness patterns -> grouped summaries -> bivariate relationships -> time trends/breaks -> segment stability.
- **Automated reconciliation**: Run `reconcile.py` (or equivalent checks) across stages/tools to verify row counts, `Decimal` totals, null counts, and hashed key overlap before sign-off.
