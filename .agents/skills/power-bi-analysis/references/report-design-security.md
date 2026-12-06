# Report Design, Security & Performance

## Interactive Report Design & Accessibility
- **Visual hierarchy**: Top KPI cards (with vs-PY / vs-Target delta) -> time trend & driver bar/waterfall -> drill-through / detail matrix.
- **Interactivity**: Configure **Sync Slicers** intentionally, edit **Interactions** (filter vs highlight on bars/cards), use **Field Parameters** for user-selected metrics/dimensions, and build focused **Drill-through** pages + clean **Report Page Tooltips** + **Bookmarks** (clear *Data* vs *Display* scope).
- **Conditional formatting**: Drive colors/icons via dedicated DAX status measures (`SWITCH(TRUE(), ...)` returning hex codes or `-1/0/1`) rather than hardcoded visual rules.
- **Accessibility**: Enforce WCAG contrast (`>= 4.5:1` text, `>= 3:1` graphical elements), alt text on every visual, logical **Tab Order** (`Selection` pane), clear units, and **Mobile Layout**.

## Security (RLS, OLS & Governance)
- **Row-Level Security (RLS)**: Apply DAX filter expressions on Dimension tables (`'DimRegion'[RegionCode] = ...` or dynamic `'DimSecurity'[Email] = USERPRINCIPALNAME()`) propagating `1:*` to Facts; check *Apply security filter in both directions* only when bridging M:N security tables cleanly.
- **Object-Level Security (OLS)**: Hide sensitive tables/columns (cost, salary) via Tabular Editor / TMDL roles; verify visuals handle hidden columns gracefully.
- **Testing & publishing**: Always test roles in Desktop (*View as*) and Service workspace security; never publish, share, or bind credentials without explicit approval.

## VertiPaq & Service Performance
- **Reduce model footprint**: Drop unused high-cardinality columns (timestamps, GUIDs, raw notes), split `DateTime` into `Date` + `Time`, and disable *Auto date/time* (use a single explicit Date table).
- **Measure & visual tuning**: Limit visuals per page (`<= 6–8` core visuals); inspect **Performance Analyzer** (DAX query time vs visual display time) and DAX Studio server timings when available.
- **Service & refresh**: Understand Pro vs Premium/Fabric capacity limits, gateway requirements for on-prem sources, and scheduled/incremental refresh SLAs.
