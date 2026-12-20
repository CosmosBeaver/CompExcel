# CompExcel

Desktop tool (`PySide6` + `fastexcel` + `polars`) to compare two Excel files, detect price/quantity/missing/duplicate anomalies, apply smart interactive filters, and export a clean CSV report.

## Vault Map
- [[User Guide]] — How to run CompExcel and search for specific anomalies/filters
- [[Rules and Goals]] — Current objectives, constraints, and evolving rules
- [[Design Decisions]] — All locked-in decisions from `/grill-me`
- [[Architecture]] — Planned modules, UI workflow, and CSV anomaly schema
- [[Roadmap]] — Build milestones and implementation progress
- [[Input Files]] — Notes on the real `.xls` samples in `input/`

## Research
- [[Excel Built-in Options]] — Spreadsheet Compare, Power Query, and their limits
- [[Open Source Alternatives]] — Free/GitHub tools and why a custom tool fits better
- [[Performance and Tech Stack]] — Runtimes, `.xls` handling, and fast reading engines

## Status
- Phase: **v1 Built & Verified** (`7/7` tests passing; ~360 ms on ~9,400 real `.xls` items)
- Launch: double-click `run.bat` (or load `profiles/inventory_sample.yaml` in Step 1).
