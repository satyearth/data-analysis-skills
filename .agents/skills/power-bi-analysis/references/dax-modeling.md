# DAX Modeling, Context & Calculations

## Beginner — Star Schema, Grain & Explicit Measures
- **Star schema**: Model numeric events in Fact tables at a declared grain (`1 row = 1 order line`); join descriptive attributes in unique Dimension tables (`DimDate`, `DimProduct`, `DimCustomer`).
- **Relationships & storage**: Prefer active `1:*` single-direction filters (`Dimension -> Fact`); hide foreign keys on Facts. Distinguish **Import** (VertiPaq in-memory, fastest DAX), **DirectQuery** (live source SQL pushdown, latency/function limits), **Direct Lake** (Fabric/Delta Parquet), and **Composite** modes.
- **Measures vs Calculated Columns**: Write **measures** for dynamic filter-responsive aggregations; reserve calculated columns for static row attributes/slicers (better pushed upstream to Power Query / SQL).
- **Zero-safe & nonadditive KPIs**: Always use `DIVIDE(num, den)` (`BLANK()` beats misleading `0%`). Handle `DISTINCTCOUNT` and ratios carefully across subtotals.

## Intermediate — Evaluation Context & Time Intelligence
- **Row vs Filter Context**: Iterators (`SUMX`, `AVERAGEX`, `FILTER`) create *row context* without filtering related tables unless `CALCULATE` triggers **context transition**.
- **`CALCULATE` modifiers**: Use simple column filters (`'DimProduct'[Category] = "Bikes"`) or `KEEPFILTERS` instead of `FILTER(FactTable, ...)`; use `REMOVEFILTERS` (modern clarity over `ALL` as filter modifier) and `ALLSELECTED` for visual-level % of total.
- **Role-playing dates**: Keep one active date relationship (e.g., `OrderDate`) and activate secondary dates (`ShipDate`) per measure via `USERELATIONSHIP(FactSales[ShipDate], 'Date'[Date])`.
- **Time intelligence**: Requires a contiguous, gap-free **Date table** marked via *Mark as date table* (`DATESYTD`, `SAMEPERIODLASTYEAR`, `DATEADD('Date'[Date], -1, YEAR)`). Guard partial periods when comparing YTD/YoY.
- **Variables (`VAR`/`RETURN`)**: Store intermediate expressions in `VAR` for readability, debugging, and single-pass evaluation.

## Advanced — Calculation Groups, Virtual Relationships & Windows
- **Calculation groups**: Use `SELECTEDMEASURE()` to apply reusable Time Intelligence (`Current`, `PY`, `YoY %`) or currency formats across dozens of base measures without measure explosion (check precedence).
- **Virtual relationships**: Use `TREATAS(VALUES(Budget[Category]), DimProduct[Category])` for disconnected budget/target tables at coarser grain than fact rows.
- **DAX Window functions**: Use `WINDOW`, `OFFSET`, and `INDEX` with explicit `ORDERBY`/`PARTITIONBY` for moving averages, running totals, and top-N comparisons without slow `EARLIER` patterns.
- **Financial & ranking**: `XIRR`/`XNPV` over irregular cashflows, dynamic `RANKX(ALLSELECTED(...), [Net Revenue], , DESC, DENSE)`, and `ISINSCOPE` for clean matrix subtotal control.
