# Power Query, Power Pivot, PivotTables & Automation

## Power Query (Get & Transform / M Language)
- **Pipeline discipline**: Separate `Staging` (connection-only) queries from `Load` queries. Select only needed columns early, filter rows early, and inspect **View Native Query** to preserve query folding on SQL/database sources.
- **Explicit types with locale**: Specify culture explicitly so `01/02/2026` never swaps month/day across machines:
  `Table.TransformColumnTypes(Source, {{"OrderDate", type date}, {"Revenue", Currency.Type}, {"CustomerID", type text}}, "en-US")`
- **Transformations**: Use **Unpivot Other Columns** for wide month cross-tabs; **Append** for identical schemas; **Merge** (Left/Inner/Anti joins) only after validating key uniqueness; inspect `Keep Errors` / `Remove Errors` in staging QA rather than silently dropping bad rows.

## Power Pivot & Data Model
- **When to escalate from formulas to Data Model**: `> 100k` rows, multiple fact/dimension tables, or distinct-count / nonadditive measures across slicers.
- **Model rules**: Build a star schema (`FactSales` -> unique `DimDate`, `DimProduct`, `DimCustomer`) with active `1:*` single-direction relationships; hide foreign keys; author explicit DAX measures (`DIVIDE([Gross Profit], [Net Revenue])`).

## PivotTables, PivotCharts & Interactive Controls
- Base PivotTables on structured Tables or the Data Model; refresh after any source update (`Data -> Refresh All`).
- Connect **Slicers** and **Timelines** (`Report Connections`) across PivotTables sharing the same cache/model; disable *GetPivotData* only when intentional, or use `CUBEVALUE`/`GETPIVOTDATA` intentionally.

## What-If Analysis, Goal Seek & Solver
- **Data Tables**: 1-variable and 2-variable sensitivity tables (`What-If Analysis -> Data Table`); set calculation mode to *Automatic except for data tables* on heavy workbooks.
- **Goal Seek**: Single decision cell targeting an output value (`Data -> What-If Analysis -> Goal Seek`).
- **Solver**: Multi-variable constrained optimization (linear Simplex LP for blending/allocation; GRG Nonlinear for smooth curves; document decision bounds, integer constraints, and sensitivity report).

## VBA & Office Scripts Governance
- Only author VBA (`.xlsm`) or Office Scripts (TypeScript for Excel on the web/Automate) when expressly requested and host-supported.
- Never open unknown `.xlsm` files with macros enabled; inspect or test only in authorized sandboxed Excel Desktop instances.
