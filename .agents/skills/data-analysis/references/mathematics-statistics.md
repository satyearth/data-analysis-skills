# Mathematics & Statistics

## Beginner — Core Formulas & Descriptive Summaries
- **Percent change**: `(new - old) / old`; undefined when `old = 0` (return `NULL`/`NA()`/`None`, never `0%`). **Percentage-point change**: `new_rate - old_rate`.
- **Weighted mean**: `sum(w * x) / sum(w)`; always compute ratios from aggregated numerator / aggregated denominator, never by averaging pre-computed group rates.
- **CAGR**: `(end / start) ^ (1 / years) - 1` (valid only when `start > 0`, `end >= 0`, `years > 0`).
- **Location & spread**: Mean/SD are sensitive to skew and extremes (sample variance uses `n - 1`, population `n`); use median + IQR (`Q3 - Q1`) for skewed distributions. Note quantile algorithms vary across Excel/SQL/pandas.

## Intermediate — Probability & Hypothesis Test Selection
- **Probability**: Conditional `P(A|B) = P(A ∩ B) / P(B)`; use Bayes' theorem with explicit base rates before interpreting precision/false-positive rates.
- **Distributions**: Binomial (fixed `n` independent trials, constant `p`), Poisson (rare event counts/rate), Normal (continuous symmetric). CLT governs sampling means for adequate `n`, not raw data normality.
- **Test selector**:
  - *2 independent groups, metric*: Welch's t-test (default; no equal-variance assumption) or Mann-Whitney U (skewed/ordinal).
  - *Paired/before-after*: Paired t-test or Wilcoxon signed-rank.
  - *3+ groups*: One-way ANOVA / Welch ANOVA, or Kruskal-Wallis.
  - *Proportions / contingency counts*: Two-proportion z-test (`n*p >= 5`), Chi-square (`expected >= 5`), or Fisher's exact (small counts).
  - *Association*: Pearson `r` (linear), Spearman `rho` (monotonic); correlation does not prove causation.
- **Reporting standard**: Always pair `p`-value with effect size (Cohen's `d`, Cramér's `V`, absolute/relative lift) and confidence interval. A `p`-value is **not** the probability `H0` is true.

## Advanced — Multiple Testing, Regression & Resampling
- **Multiple comparisons**: Predefine primary outcome, `alpha`, and power (`1 - beta`); avoid optional stopping. Control family-wise error (Bonferroni: `alpha / m`) for strict confirmatory gates or FDR (Benjamini-Hochberg) for multi-segment screening.
- **Regression diagnostics**: Check linearity, residual homoskedasticity, influential leverage points (Cook's distance), multicollinearity (VIF > 5–10), and omitted confounders; separate predictive accuracy from causal claims.
- **Nonparametric intervals**: Use bootstrap resampling (respecting cluster/time blocks when dependent) or permutation tests when parametric assumptions fail.
