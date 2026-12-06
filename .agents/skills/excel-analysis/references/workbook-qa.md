# Workbook Design, Security & QA

## Dashboard & Visual Standards
- **Layout**: Executive KPI summary strip -> trend & driver charts -> slicer/filter bar -> granular detail/QA tab.
- **Chart selection**: Column/bar (zero baseline) for categories, line for time, waterfall for P&L/variance bridges, combo/scatter for driver correlation; avoid 3D charts and cluttered dual axes.
- **Formatting & validation**: Use **Data Validation** dropdown lists (`=Lists!$A$2:$A$10`) and **Conditional Formatting** (icon/color rules without hardcoding values) to prevent bad data entry; enable accessibility (readable contrast, descriptive chart titles, units).

## Security & Integrity Risks
- **Formula injection**: Untrusted CSV strings starting with `=`, `+`, `-`, `@`, `\t`, or `\r` must be written explicitly as text (`write_string` / `strings_to_formulas: False` in XlsxWriter, or leading `'`).
- **Hidden active content**: Always inspect for `xl/vbaProject.bin`, external workbook links (`xl/externalLinks`), hidden/`veryHidden` sheets, XML external entities, and unexpected comments before sharing.
- **Precision & date-system traps**: Excel stores 15 significant digits (credit cards/long IDs truncate if stored as numbers—store as text). Check `1900` (Windows default; inherits 1900 leap-year bug) vs `1904` (legacy Mac) workbook date systems before copying serial dates between workbooks.

## Static Validation vs. Native Excel Desktop QA
1. **Static inspection (`scripts/inspect_workbook.py`)**: Audit sheet states, Excel Tables, defined names, error cells (`#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`, `#SPILL!`), volatile formulas, external links, and VBA macro presence without executing Excel.
2. **Library generation caveat**: `openpyxl` and `XlsxWriter` do **not** evaluate formulas (`XlsxWriter` only embeds caller-supplied cached values; `openpyxl` leaves formula cache empty). Never report static file checks as recalculated formula proof.
3. **Native Desktop QA (when Excel is available)**: Open workbook, force full recalculation (`Ctrl+Alt+F9`), verify zero error cells, test slicers/PivotTable refresh/Power Query refresh, check print/page layout, and reconcile totals against source CSV/SQLite via `reconcile.py`.
