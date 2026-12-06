# Python Statistics, Forecasting & Analytical ML

## Hypothesis Testing & Inference (`SciPy` & `Statsmodels`)
- **Two groups**: `scipy.stats.ttest_ind(a, b, equal_var=False)` (Welch default) or `mannwhitneyu(a, b, alternative="two-sided")` for skewed/ordinal data; `ttest_rel` / `wilcoxon` for paired designs.
- **Categorical & multi-group**: `chi2_contingency` (check expected cell counts `>= 5`; else `fisher_exact` for `2x2`), `f_oneway` / `kruskal`, `proportions_ztest` (`statsmodels.stats.proportion`).
- **Power & multiple testing**: `TTestIndPower().solve_power(...)` for MDE/sample-size planning; `multipletests(..., method="fdr_bh")` for FDR adjustment.
- **Regression & diagnostics (`statsmodels`)**: `sm.OLS` / `sm.GLM` with `HC3` robust standard errors (`cov_type="HC3"`), VIF check (`variance_inflation_factor`), residual Q-Q / Breusch-Pagan checks; keep predictive vs causal claims distinct.

## Analytical ML Workflows (`Scikit-Learn`)
- **Leak-free pipelines**: Always wrap preprocessing (`SimpleImputer`, `StandardScaler`, `OneHotEncoder(handle_unknown="ignore")`) inside `ColumnTransformer` + `Pipeline` fit strictly inside training folds (`cross_validate` / `StratifiedKFold`).
- **Customer segmentation**: Scale skewed behavioral RFM/usage features (`PowerTransformer` or log1p + `RobustScaler`); evaluate `KMeans` via silhouette score and business interpretability across `k`.
- **Anomaly detection**: Start with interpretable IQR/MAD bounds (`analyze_csv.py` / `profile_csv.py --deep`) before `IsolationForest` / `LocalOutlierFactor`; inspect precision on known labels.

## Time Series & Forecasting (`Statsmodels` & `Scikit-Learn`)
- Reindex to complete calendar frequency first; inspect `seasonal_decompose` and `acf`/`pacf` (`adfuller` + `kpss`).
- Always evaluate against naive and seasonal-naive baselines using `TimeSeriesSplit` (or rolling/expanding origin); report `MAE`, `RMSE`, `WAPE`/`sMAPE`, and prediction intervals.
