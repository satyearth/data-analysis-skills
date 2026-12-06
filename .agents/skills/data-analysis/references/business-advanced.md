# Business & Advanced Analytics

## Beginner — KPI Contracts & Diagnostic Framing
- **KPI specification**: Every metric needs numerator, denominator, grain, eligible population, period, filters, exclusions, unit, and owner.
- **Question tiers**: Separate *descriptive* (what happened), *diagnostic* (why it moved), *predictive* (what is likely), and *prescriptive* (what action optimizes an objective under constraints).
- **Period & variance**: Compare like-for-like periods (`MoM`, `QoQ`, `YoY`); mark partial periods. Budget variance = `Actual - Budget` (state favorable direction: higher revenue = favorable, higher cost = unfavorable).
- **Drivers**: Decompose revenue change into **Volume**, **Price**, and **Mix** effects before attributing root cause. Use Pareto/ABC (`cumulative share` with explicit thresholds, e.g., A <= 80%, B <= 95%, C > 95%).

## Intermediate — Customer, Funnel & Basket Frameworks
- **Cohort retention**: Anchor each user to their first qualifying entry event/period; track fixed elapsed intervals (`M0, M1, ...`). Retention = `active_in_period / original_cohort_size`. Flag immature cohorts.
- **Churn**: State observation window, inactivity/cancellation trigger, and eligible base at period start.
- **Funnel**: Enforce ordered timestamps per entity within a conversion window (`step_k_ts >= step_{k-1}_ts`); deduplicate users per step and state whether denominator is top-of-funnel or prior step.
- **RFM**: Pick explicit `as_of_date`; compute `Recency` (days since last valid order), `Frequency` (distinct valid orders), `Monetary` (net spend); document quantile/scoring direction.
- **Market basket**: `Support(A,B) = P(A ∩ B)`, `Confidence(A->B) = P(B|A)`, `Lift = Confidence / P(B)`. Always distinguish order/basket grain from line-item grain.
- **CLV**: State gross margin %, retention/hazard assumptions, horizon, and discount rate; distinguish historical realized value from projected LTV.

## Advanced — Experimentation & Observational Causality
- **A/B testing**: Pre-specify randomization unit (user vs session vs geo), primary metric, guardrail metrics, MDE, sample size, and test duration (full weekly cycles).
  - Run **Sample Ratio Mismatch (SRM)** chi-square test (`p < 0.001` invalidates readout); check novelty/network interference; report Intention-to-Treat (ITT) + CIs; apply **CUPED** using strictly pre-experiment covariates for variance reduction.
- **Observational causality**: Regression adjustment alone does not identify causality. State identification assumptions explicitly (Difference-in-Differences parallel trends, propensity matching overlap, Instrumental Variables relevance/exclusion) and check Simpson's paradox across subgroups.
