# Workbook QA Checklist
- [ ] Source preserved; output written to new `.xlsx` path
- [ ] Static inspection clean (`inspect_workbook.py`: no unexpected macros, external links, hidden sheets, or `#REF!`/`#DIV/0!`/`#SPILL!` errors)
- [ ] IDs with leading zeros (`00412`) stored as text, not numeric
- [ ] Formula strings sanitized (`=`, `+`, `-`, `@` neutralized for untrusted text)
- [ ] Zero-denominator ratios guarded with `IF(denom=0, NA(), ...)`
- [ ] Date system (`1900` vs `1904`) and locale verified
- [ ] Native Excel Desktop recalculation (`Ctrl+Alt+F9`) + Pivot/PQ refresh status recorded (`passed` / `not run`)
- [ ] Totals reconciled against source via `reconcile.py`
