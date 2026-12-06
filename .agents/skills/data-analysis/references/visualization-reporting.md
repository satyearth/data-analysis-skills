# Visualization & Executive Reporting

## Beginner — Chart Selection & Integrity
| Analytical Question | Recommended Chart | Key Integrity Rule |
|---|---|---|
| Category comparison | Horizontal/vertical bar | Always start quantitative axis at **zero** |
| Ordered time trend | Line chart | Evenly spaced time axis; mark missing gaps |
| Distribution / spread | Histogram, boxplot, violin | State bin width / sample size `n` |
| Relationship (2 metrics) | Scatter plot | Label outliers; add trendline only if justified |
| Matrix / cohort / intensity | Heatmap | Sequential palette; annotate key cells |
| Additive bridge / variance | Waterfall | Clearly separate start, +/- drivers, and end |
| Ordered stage drop-off | Funnel | Consistent user denominator across stages |

- **Avoid**: 3D charts, pie/donut charts with `> 5–6` slices, misleading dual axes, and unanchored area fills.

## Intermediate — Accessibility & Dashboard Layout
- **Accessibility**: Use colorblind-safe palettes (distinguishable without relying solely on red/green), readable font sizes, contrast `>= 4.5:1`, direct data labels where helpful, and explicit units/currency.
- **Information hierarchy**: Top row = Executive KPIs + vs-target/prior context -> Middle = Time trends & driver breakdowns -> Bottom = Granular filterable detail tables.
- **Chart metadata**: Every chart/table needs a clear action-oriented title, subtitle with scope/date window/filters, and data source caption.

## Advanced — Decision-Ready Narrative
1. **Bottom-line up front**: Lead with the decision answer and quantified impact (`+12.4% YoY, +$48K net`).
2. **Separate fact from interpretation**: Cite observed numbers before proposing causes or sensitivity scenarios.
3. **Audit appendix**: Include metric definitions, exclusions, sample limitations, and validation status (`passed`/`failed`/`not run`).
