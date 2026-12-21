# Roadmap

> Implementation plan for CompExcel v1.
> Back to [[Index]] | Blueprint: [[Architecture]] | Rules: [[Rules and Goals]].

## Milestones
- [x] **1. Scaffolding & Dependencies** — `requirements.txt`, `run.bat`, `.venv` (`fastexcel`, `polars`, `PySide6`, `PyYAML`, `rapidfuzz`, `pytest`)
- [x] **2. Core Ingestion & Profiles** — `loader.py`, `layout.py`, `profile.py` (`.xls`/`.xlsx` string-safe loading, header/data-row detection, layout auto-grouping, YAML/JSON profiles)
- [x] **3. Comparison Engine, i18n & CSV Export** — `compare.py`, `i18n.py`, `export.py` (ID normalization, blank-ID skip counter, duplicate holdout, exact `Decimal` price/qty diff, smart tag/prefix filters, optional fuzzy name hints, Română/English CSV export)
- [x] **4. PySide6 Desktop GUI** — `ui/preview_model.py`, `ui/main_window.py`, `__main__.py` (live Română/English toggle, 4-step workflow, virtualized preview table)
- [x] **5. Starter Profile & Verification** — `profiles/inventory_sample.yaml`, `tests/test_compexcel.py` (7/7 passing; real `.xls` pair of ~9,400 items compared in **~360 ms**)

## Possible Next Steps (v1.1+)
- [x] **Tab 4 Column Sorting & Excel-Style Filters** — Click header to sort (Asc/Desc/Off, numeric + `|Diff|`, blanks at bottom), Excel-style `▼` unique-values checklist per column, Clear Filters + Showing X/Y counter, CSV exports filtered & sorted view.
- Bundle standalone Windows `.exe` with PyInstaller if distribution without Python is needed.
