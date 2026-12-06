# Time Series & Forecasting

## Beginner — Calendar Alignment & Hygiene
1. Sort timestamps ascending; declare explicit frequency (`D`, `W`, `M`, `Q`) and timezone.
2. Reindex to a complete calendar grid to separate **missing intervals** (unobserved/outage) from **zero activity**.
3. Align periods cleanly (avoid comparing a 28-day February or partial MTD against a full 31-day month without normalizing or labeling `MTD`).

## Intermediate — Decomposition, Baselines & Classical Models
- **Explore structure**: Inspect trend, seasonal cycles (day-of-week, month-of-year), structural breaks (pricing/tracking changes), and outliers before modeling.
- **Mandatory baselines**: Always benchmark against **Naive** (`y_t = y_{t-1}`) and **Seasonal Naive** (`y_t = y_{t-m}`). A complex model that fails to beat seasonal naive adds complexity without value.
- **Model selection**: Moving averages / Exponential Smoothing (ETS: level, trend, seasonality) for smooth business series; check stationarity (ADF/KPSS) and ACF/PACF before differencing for ARIMA/SARIMA; add exogenous regressors (`SARIMAX`) only when future drivers are known or reliably forecast.

## Advanced — Backtesting, Metrics & Drift
- **Leak-free backtesting**: Evaluate using rolling-origin or expanding-origin cross-validation strictly preserving temporal order. Fit scalers, imputers, and seasonal encoders inside each training window only.
- **Metric selection**:
  - `MAE` (interpretable scale-dependent units), `RMSE` (penalizes large misses), `MASE` (scale-free vs naive baseline).
  - Avoid `MAPE` when actuals can be `0` or near-zero (explodes/undefined); prefer `sMAPE` or `WAPE` (`sum(|err|) / sum(|actual|)`).
- **Reporting**: Deliver point forecasts alongside prediction intervals (`80%`/`95%`), forecast horizon, exogenous assumptions, out-of-sample error vs baseline, and residual/drift caveats—never present forecasts as guarantees.
