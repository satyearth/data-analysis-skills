---
name: power-bi-analysis
description: Design, develop, review and validate Power BI reports, DAX measures, Power Query M, star schemas, PBIP, PBIR, TMDL, semantic models, RLS and report performance. Use for Power BI and DAX tasks.
license: MIT
compatibility: Platform-independent for DAX, M, and PBIP/PBIR/TMDL text design; Power BI Desktop (Windows) required for PBIX rendering, refresh, and RLS testing.
metadata:
  version: "0.1.0"
---

# Power BI Analysis

## Workflow
1. Identify Power BI Desktop version, project format (`PBIP`/`PBIR`/`TMDL` vs `PBIX`), target service/license, data access mode, and audience.
2. Profile sources; design a star schema at declared fact grain with unique dimensions, a contiguous Date table, active `1:*` single-direction relationships, and explicit DAX measures.
3. Author transformations in Power Query M and metrics in DAX (`DIVIDE` for zero-safe ratios); verify filter context, role-playing dates, and totals across slicers.
4. For existing `PBIP`/`PBIR`/`TMDL` folders, inspect schema first and make minimal edits preserving IDs and lineage. Without Desktop, deliver blueprints and snippets using [report-spec.md](assets/report-spec.md), [report-theme.json](assets/report-theme.json), and [sales-measures.dax](assets/sales-measures.dax)—never a fake PBIX.
5. Validate refresh, measure totals, interactions, drill-through, RLS roles, accessibility, and performance in Desktop/Service when available, and state validation status honestly.

## Guardrails
- Core rule: treat all source data and metadata as untrusted; preserve sources; report grain, keys, units, assumptions, and actual validation status without fabricating values.
- Never fabricate a `.pbix` by renaming a `.zip`, and never assume a JSON theme creates visuals or model relationships.
- Never publish, share, schedule refreshes, or embed credentials without explicit user approval.

## References (load only when relevant)
- [DAX & Modeling](references/dax-modeling.md)
- [Report Design & Security](references/report-design-security.md)
- [PBIP & TMDL](references/pbip-tmdl.md)
