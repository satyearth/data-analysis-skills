# Domain Metric Starters & Pitfalls

| Domain | Core Metrics | Common Grain / Definition Caveats |
|---|---|---|
| Sales | Net revenue, units, AOV, win rate | Separate gross vs net (returns/discounts/tax); order vs line grain |
| Marketing | CAC, ROAS, CPA, CTR, CVR | Attribution window, organic vs paid spend scope, click vs view-through |
| Finance | Gross/EBITDA margin, budget variance, FCF | Accrual vs cash basis, FX conversion date, fiscal vs calendar year |
| Retail / E-com | Basket size, sell-through, repeat rate | Transaction vs item grain; cancelled vs fulfilled orders |
| HR / People | Headcount, attrition/turnover, tenure | Average eligible headcount denominator; voluntary vs involuntary; privacy |
| Healthcare | LOS, readmission (30d), wait time | Index encounter eligibility; censor transfers/deaths; strict PHI minimization |
| Supply Chain | OTIF, lead time, inventory turns, fill rate | Promised vs requested date; COGS vs unit inventory valuation basis |
| Product / SaaS | DAU/WAU/MAU, activation, NRR, logo churn | Bot/internal filtering, identity stitching, expansion vs contraction |
| Operations | Throughput, defect rate (DPMO), cycle time | Capacity calendar vs wall-clock time; scrap/rework denominators |
| Risk / Fraud | Chargeback/loss rate, precision, recall | Label maturity lag; severe class imbalance (PR-AUC over accuracy) |
| Web / Digital | Sessions, engaged rate, funnel CVR | Bot traffic, consent/cookie loss, tracking-schema breaks |
| Banking / Credit | Delinquency (30/60/90 DPD), NPL, PD/LGD | Regulatory reporting cutoffs, write-off recovery treatment, confidentiality |

*Never assume domain definitions are universal; confirm approved business definitions before reporting.*
