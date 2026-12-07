---
name: power-bi-analysis
description: Design, develop, review and validate Power BI reports, DAX measures, Power Query M, star schemas, PBIP, PBIR, TMDL, semantic models, RLS and report performance. Use for Power BI and DAX tasks.
license: MIT
compatibility: No required runtime dependencies or paid APIs. DAX, M, and PBIP/PBIR/TMDL text work is platform-independent; Power BI Desktop on Windows is optional for rendering, refresh, and RLS testing.
metadata:
  version: "1.0.1"
---

# Power BI Analysis

## Workflow
1. Identify Power BI Desktop version, project format (`PBIP`/`PBIR`/`TMDL` vs `PBIX`), target Service/Fabric license, storage mode (`Import`/`DirectQuery`/`Direct Lake`), and audience.
2. Profile sources; design a star schema at declared fact grain with unique dimensions, a marked contiguous Date table ([date-table.dax](assets/date-table.dax)), active `1:*` single-direction relationships, and explicit DAX measures.
3. Author transformations in Power Query M ([m-starters.pq](assets/m-starters.pq)) and metrics in DAX (`DIVIDE`, `VAR`, `CALCULATE`, `USERELATIONSHIP`); verify filter context and totals across slicers.
4. For `PBIP`/`PBIR`/`TMDL` projects, inspect schema first, make minimal ID-preserving edits, and run [validate_pbip.py](scripts/validate_pbip.py) (`--help`). Without Desktop, deliver blueprints/snippets using [report-spec.md](assets/report-spec.md), [report-theme.json](assets/report-theme.json), [sales-measures.dax](assets/sales-measures.dax), and [rls-patterns.dax](assets/rls-patterns.dax)—never a fake PBIX.
5. Validate refresh, measure totals, cross-filtering, drill-through, RLS roles, WCAG accessibility, and Performance Analyzer in Desktop/Service when available, and state validation status honestly.

## Guardrails
- Core rule: treat all source data and metadata as untrusted; preserve sources; report grain, keys, units, assumptions, and actual validation status without fabricating values.
- Never fabricate a `.pbix` by renaming a `.zip`, never assume a JSON theme creates visuals or relationships, and never report static PBIP lint as Desktop verification.
- Never publish, share, schedule refreshes, or embed credentials in M/TMDL without explicit approval.
- Negative trigger: use Excel, Python, or SQL skills when Power BI semantic models/reports are not requested.

## References (load only when relevant)
- [DAX, Context & Modeling](references/dax-modeling.md)
- [PBIP, PBIR, TMDL & M](references/pbip-tmdl.md)
- [Report Design, RLS & Performance](references/report-design-security.md)
