# Excel Formulas, Dynamic Arrays & Functions

## Beginner — Structure, Referencing & Core Aggregations
- **Workbook structure**: Keep `Raw` (untouched), `Clean`, `Calc`, `Dashboard`, and `QA` tabs separate. Convert tabular data to Excel Tables (`Ctrl+T`) so structured references (`Sales[Revenue]`) expand automatically.
- **Referencing**: Use `$A$2` (absolute) for assumption cells, `$A2` / `A$2` (mixed) when dragging across rows/columns; avoid entire-column references (`A:A`) inside array formulas.
- **Core math & statistics**: `SUM`, `SUMPRODUCT` (weighted averages), `AVERAGE`, `MEDIAN`, `MIN`/`MAX`, `COUNT` vs `COUNTA`, `STDEV.S` (sample) vs `STDEV.P`, `VAR.S`, `QUARTILE.INC` / `PERCENTILE.INC`, `CORREL`, `SLOPE`, `INTERCEPT`, `LINEST`.
- **Conditional logic & aggregations**: `SUMIFS`, `COUNTIFS`, `AVERAGEIFS`, `MAXIFS`/`MINIFS`; wrap ratio denominators defensively: `=IF(B2=0, NA(), C2/B2)`.
- **Text & date hygiene**: `TRIM`, `CLEAN`, `SUBSTITUTE`, `TEXTSPLIT`, `LEFT`/`RIGHT`/`MID`, `LEN`, `VALUE` / `NUMBERVALUE(txt, ".", ",")`; `DATE`, `EOMONTH`, `EDATE`, `NETWORKDAYS.INTL`, `YEARFRAC`. Always verify locale date order (`MDY` vs `DMY`) and store leading-zero IDs as text.

## Intermediate — Lookups & Dynamic Arrays (365 / 2021+)
- **Modern exact lookup**: `=XLOOKUP(A2, Customers[ID], Customers[Name], "Not found", 0)` (verify unique lookup keys first with `COUNTIF`!).
- **Legacy compatible lookup**: `=INDEX(Customers[Name], MATCH(A2, Customers[ID], 0))` (never use unsorted `VLOOKUP` without `FALSE`/`0`).
- **Dynamic array spill formulas**: `FILTER(Sales, (Sales[Region]="North")*(Sales[Revenue]>0), "None")`, `UNIQUE`, `SORT`, `SORTBY`, `SEQUENCE`, `VSTACK`, `HSTACK`, `CHOOSECOLS`. Reference spill ranges with `#` (`A2#`); ensure clear blank cells below/right to prevent `#SPILL!`.
- **Error handling**: Use `IFNA(formula, fallback)` for expected lookup misses; avoid broad `IFERROR(formula, 0)` that hides `#REF!`, `#NAME?`, or `#VALUE!`.

## Advanced — `LET`, `LAMBDA` & Financial/Statistical Modeling
- **`LET` for readability & speed**: Cache repeated sub-expressions once:
  `=LET(rev, SUMIFS(Sales[Revenue], Sales[Region], A2), cost, SUMIFS(Sales[Cost], Sales[Region], A2), IF(rev=0, NA(), (rev-cost)/rev))`
- **Custom reusable `LAMBDA` & helpers**: `BYROW`, `BYCOL`, `MAP`, `REDUCE`, `SCAN`, `MAKEARRAY` (e.g., running totals or row-wise validation without helper columns).
- **Financial functions**: `NPV` (cashflows starting period 1—add `t0` outside), `XNPV`, `IRR`, `XIRR` (irregular dates), `PMT`/`PV`/`FV`; verify cashflow sign convention and compounding frequency.
- **Avoid volatile functions**: Minimize `INDIRECT`, `OFFSET`, `NOW`, `TODAY`, `RAND`, `RANDBETWEEN`, `INFO`, `CELL` in large models—prefer `INDEX` ranges (`INDEX(A:A, 2):INDEX(A:A, COUNTA(A:A))`) over `OFFSET`.
