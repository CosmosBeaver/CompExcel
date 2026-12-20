# Open Source Alternatives

> Free/FOSS variants researched for comparing Excel files.
> Back to [[Index]] | See also: [[Excel Built-in Options]], [[Performance and Tech Stack]].

| Tool / Repo | Lang / Type | `.xls` Support | Report Output | Key Limitations for Our Goal |
|---|---|---|---|---|
| `meerola/diffxl` | Python CLI | Yes (`.xls`, `.xlsx`, `.xlsm`, `.csv`) | HTML, `.xlsx` | Requires UID key; no built-in MD/CSV anomaly report or smart tag filtering |
| `python-excel-automation/excel-diff` | Python CLI | Via pandas (if `xlrd`/`calamine`) | `.xlsx` (`changes.xlsx`) | Basic key/position diff; no MD/CSV report or multi-sheet tag filtering |
| `capitalone/datacompy` | Python lib | Via pandas/polars | Text summary | Library (not turnkey app); no sheet/tag filtering UI; great for reconciliation logic |
| `paulfitz/daff` | JS/Py CLI | CSV/tables only | Table diff / HTML | Doesn't read Excel directly; needs conversion first |
| `rafal-dot/xlsxDiff` | Python | `.xlsx` only | Diff output | Doesn't support legacy `.xls` |
| `heddi/sheets-diff` | Rust crate | `.xlsx` only | `WorkbookDiff` | No `.xls` support; library only |
| `nabbisen` Quick Diff Excel Viewer | Rust GUI | `.xlsx` only | Unified diff GUI | No `.xls` support; visual only, no anomaly report |
| `sinlov/git-extra-diff-excel` | Go CLI | `.xlsx` | Git text diff | Meant for `git diff`, not inventory anomaly audits |
| **WinMerge** (with plugin) | Windows GUI | Via plugin / CSV | Visual diff | Raw zipped XML by default; awkward for key-based item/price matching |
| **LibreOffice Calc** | Desktop FOSS | Yes | In-app track changes | Built for `.ods` sequential edits; clumsy for two separate Excel forks; no anomaly CSV/MD |
| **xlCompare** *(note: NOT FOSS)* | Windows app | Yes | Paywalled | Free tier views diffs only; **saving/exporting reports requires paid Pro** |

## Takeaway
- **Closest ready-made option:** `meerola/diffxl` (if HTML/XLSX diff of clean keyed tables is enough) or `datacompy` as a Python library.
- **Why a custom tool still makes sense:** Legacy `.xls` support, messy multi-sheet inventory layouts (see [[Input Files]]), smart tag + sheet filtering, and clean CSV/MD anomaly reports.
