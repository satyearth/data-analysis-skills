# Excel Formula Pattern Catalog

- **Safe ratio**: `=IF(B2=0, NA(), C2/B2)`
- **Exact lookup with missing default**: `=XLOOKUP(A2, DimProduct[ProductID], DimProduct[Category], "Missing", 0)`
- **Legacy exact lookup**: `=INDEX(DimProduct[Category], MATCH(A2, DimProduct[ProductID], 0))`
- **Multi-criteria sum**: `=SUMIFS(Sales[Revenue], Sales[Region], $A2, Sales[Date], ">="&$B$1, Sales[Date], "<"&$C$1)`
- **Weighted average**: `=IF(SUM(Sales[Units])=0, NA(), SUMPRODUCT(Sales[Price], Sales[Units])/SUM(Sales[Units]))`
- **Dynamic filtered top-N spill**: `=TAKE(SORT(FILTER(Sales, Sales[Region]="North"), 5, -1), 10)`
- **Single-evaluation `LET` margin**: `=LET(r, SUM(Sales[Revenue]), c, SUM(Sales[Cost]), IF(r=0, NA(), (r-c)/r))`
- **Running total via `SCAN` (dynamic array)**: `=SCAN(0, Sales[Revenue], LAMBDA(acc, x, acc + x))`
