# PBIP, PBIR, TMDL & Power Query M

## Project Formats (`PBIP` / `PBIR` / `TMDL`)
- **PBIP** (`<name>.pbip`): JSON entry manifest pointing to `.Report/` and `.SemanticModel/` folders for Git-friendly source control.
- **PBIR**: Enhanced JSON report definition (`definition.pbir`, pages/visuals JSON); preserves visual IDs and enables clean diffs.
- **TMDL** (Tabular Model Definition Language): Human-readable, indentation-sensitive text files (`model.tmdl`, `relationships.tmdl`, `tables/*.tmdl`) replacing monolithic `model.bim`. Preserve exact indentation style (tabs by default in Desktop exports; never mix tabs and spaces).
- **Schema rule**: Always inspect an existing Desktop-generated `PBIP`/`PBIR`/`TMDL` project before editing; preserve object IDs and lineage. Never rename a `.zip` to `.pbix`.

## Power Query M Best Practices
- **Upstream shaping**: Filter rows, remove unused columns, set explicit types with locale (`"en-US"`), and fold transformations to SQL/Warehouse sources before VertiPaq import.
- **Incremental refresh parameters**: Declare `RangeStart` and `RangeEnd` (`DateTime` parameters) and filter `[OrderDate] >= RangeStart and [OrderDate] < RangeEnd` so Service partitions incrementally without full reloads.
- **Data security in M**: Never embed passwords, tokens, or secrets inside `.pq`/TMDL partition expressions—use Power BI Gateway / OAuth credential bindings.

## Static Validation vs. Desktop Verification
1. Run `scripts/validate_pbip.py` locally to verify JSON syntax, theme hex colors, TMDL indentation, active relationship uniqueness, DAX syntax/`DIVIDE`/`IFERROR` lint, and secret leaks.
2. Open in **Power BI Desktop (Windows)** to verify model refresh, measure totals across slicers, cross-filtering, and RLS roles—never report static lint as Desktop validation.
- References: `https://learn.microsoft.com/power-bi/developer/projects/projects-overview`, `https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view`.
