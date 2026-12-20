# Rules and Goals

> Living document. Update as requirements change during design and build.
> Back to [[Index]].

## Goals
- Compare **2 Excel files** (`.xls`/`.xlsx`) and detect anomalies:
  - Missing items (`MISSING_IN_A`, `MISSING_IN_B`)
  - Duplicate IDs (`DUPLICATE_IN_A`, `DUPLICATE_IN_B`, held out of price/qty diffs until unique)
  - Exact price and/or quantity mismatches (no text-field diffs; tolerance `0.0`)
  - Optional fuzzy name suggestions for missing items (hints only, never auto-merged)
- Support **smart filtering** via a native **PySide6 (Qt)** desktop interface:
  - Select specific sheets/pages from discovered sheet names
  - Auto-grouped layout detection with raw row preview to pick header row & map columns (with per-sheet override)
  - Pick/exclude unique category/tag values discovered in the data
  - Save/load selections as reusable JSON/YAML profiles
- Export a single flat **`.csv`** report (`utf-8-sig` for Romanian diacritics) with context columns.
- Include a **Română / English** language toggle button in the UI; exported CSV headers and anomaly labels follow the selected language.
- Stay **fast and efficient** on workbooks with thousands of rows each (`fastexcel` + `polars`, `O(n + m)` joins).
- Launch easily via `.venv` + double-click `run.bat` (optional PyInstaller `.exe` later).

## Rules & Constraints
- **Free / open-source** dependencies only (no paid licenses).
- **All code written in English** (localized UI/CSV text lives in an i18n module, not hardcoded in logic).
- **Comment rarely**: only explain *why* something is needed when code is abstract/non-obvious — never *what* it does.
- Support **legacy `.xls`** files (see [[Input Files]]), not just `.xlsx`.
- Always read Excel sheets with `dtypes="string"` first so `#NAME?` or mixed cells never crash ingestion.
- Skip blank-ID rows (report count) to avoid footer/total row noise (`TOTAL-CASARE`, etc.).
- Keep knowledge in `Documentation/` as short, linked Obsidian notes (`[[wikilinks]]`).
- Keep raw Excel input files out of Git (`*.xls` in `.gitignore`).
- Isolate Python dependencies in local `.venv`.

## Non-Goals (Current)
- Full cell-formatting / macro / VBA diffing (focus is on **item data anomalies**).
- Cloud uploads or external SaaS (local processing only).
