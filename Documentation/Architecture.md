# Architecture

> Concise blueprint for CompExcel v1.
> Back to [[Index]] | Decisions: [[Design Decisions]] | Stack: [[Performance and Tech Stack]].

## Planned Folder Structure
```text
CompExcel/
  run.bat                    # Double-click launcher (.venv)
  requirements.txt           # fastexcel, polars, PySide6, PyYAML, rapidfuzz (optional)
  profiles/                  # Saved JSON/YAML comparison profiles (incl. sample inventory profile)
  src/compexcel/
    __main__.py              # Launches PySide6 GUI
    loader.py                # fastexcel + polars loader (dtypes="string", sheet discovery)
    layout.py                # Auto-groups sheets by header signature + parses header/data rows
    profile.py               # Profile dataclass + JSON/YAML load/save
    compare.py               # Key normalization, filtering, O(n+m) join, exact price/qty diff, optional fuzzy hints
    export.py                # Single flat CSV writer (utf-8-sig) following active UI language
    i18n.py                  # Română / English translations for UI labels, CSV headers, and anomaly types
    ui/
      main_window.py         # Step-based desktop GUI (Files -> Sheets & Layout -> Filters -> Results)
      preview_model.py       # QAbstractTableModel for fast virtualized preview of thousands of rows
  Documentation/             # This Obsidian vault
  input/                     # Local sample .xls files (gitignored)
```

## UI Workflow
1. **Files & Profile:** Pick File A & File B (`.xls`/`.xlsx`), optionally Load/Save a profile.
2. **Sheets & Layout:** Checkboxes for discovered sheets (with row counts). Auto-grouped layout cards show a raw top-row preview so you click the header row (and optional data-start row for merged headers like `Cont *`). Map `ID`, `Price`, `Quantity` (optional), `Name` (context / fuzzy hints), and `Tag/Category` column(s) once per layout group (with optional per-sheet override).
3. **Smart Filters:** Displays discovered unique values (with counts) from mapped Tag/Category column(s) to include/exclude, plus ID prefix/contains filters and a toggle for optional fuzzy name hints.
4. **Compare & Export CSV:** Summary counters (matched, missing A/B, price mismatch, qty mismatch, duplicates, blank IDs skipped), filterable virtualized Qt table preview, and **Export CSV**.

## CSV Anomaly Schema
One flat row per anomaly (`utf-8-sig`):
`anomaly_type`, `item_id_norm`, `item_id_a`, `item_id_b`, `name_a`, `name_b`, `price_a`, `price_b`, `price_diff`, `qty_a`, `qty_b`, `qty_diff`, `sheet_a`, `row_a`, `sheet_b`, `row_b`, `tag_a`, `tag_b`, `fuzzy_hint`

`anomaly_type` values:
- `MISSING_IN_B`
- `MISSING_IN_A`
- `PRICE_MISMATCH`
- `QTY_MISMATCH`
- `PRICE_AND_QTY_MISMATCH`
- `DUPLICATE_IN_A`
- `DUPLICATE_IN_B`
