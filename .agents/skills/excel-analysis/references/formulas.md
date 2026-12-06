# Formula patterns
Examples assume English Excel syntax and structured table Sales; adapt names and separators.
- SUM, AVERAGE, MEDIAN, COUNT, COUNTA, MIN/MAX, STDEV.S, VAR.S, QUARTILE.INC; use SUMIFS/COUNTIFS for criteria and explicit denominators.
- `=SUMIFS(Sales[Revenue],Sales[Region],A2)`; `=IF(B2=0,NA(),C2/B2)`; `=XLOOKUP(A2,Customers[ID],Customers[Name],"Not found",0)`; legacy exact match `=INDEX(B2:B100,MATCH(E2,A2:A100,0))`. Verify unique lookup keys.
- IF, AND, OR, IFERROR (do not mask unexpected errors), SWITCH, LET, LAMBDA, FILTER, UNIQUE, SORT, SORTBY and spill ranges (version dependent).
- TRIM, CLEAN, SUBSTITUTE, TEXTSPLIT, LEFT/RIGHT/MID, VALUE; DATE, EDATE, EOMONTH, NETWORKDAYS; parse dates with known locale. Distinguish blank from 0; use absolute/mixed references when copying formulas.
- Data validation, conditional formatting, sorting/filtering, pivot tables, pivot charts, slicers/timelines. Goal Seek for one variable, Solver for constrained optimization, scenario manager/data tables for what-if. Test native features in Excel.
