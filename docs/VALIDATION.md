# Validation record

Environment: Linux, Python 3.13.5.

- 12 automated unittest cases passed (no skips): manifest naming/reference checks, bounded profile, bad headers/rows, blanks/duplicates, sales totals, nonfinite rejection, read-only SQLite and parameter binding, installation conflict prevention, JSON theme parsing, Excel static workbook and formula-injection checks.
- Five YAML manifests also parsed using PyYAML. This is a local validation, not a run of the official skills-ref validator.
- Sample expected totals: net revenue 430, cost 258, gross profit 172, gross margin 40%, 5 distinct orders. SQLite uses integer minor units.
- Excel helper output was parsed with openpyxl and checked for cached values and formulas; no native recalculation was performed.
- Not run: Codex/Antigravity activation and agent evaluations, Windows installation, Power BI Desktop import/theme/DAX validation, native Excel recalculation or pivots, large dataset benchmarks, dependency vulnerability audit.
- No network requests are made by bundled helper scripts. Agent host privacy depends on its own configuration.
