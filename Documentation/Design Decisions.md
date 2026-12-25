# Design Decisions

> Locked-in decisions from `/grill-me`.
> Back to [[Index]] | Related: [[Rules and Goals]], [[Architecture]].

| #   | Area                         | Decision                                            | Rationale                                                                                                                                                                         |
| --- | ---------------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Compare vs. Adopt            | Custom Python tool                                  | Build from scratch with Python 3.13 + `fastexcel` + `polars` (fast Rust-backed `.xls`/`.xlsx` reader)                                                                             |
| 2   | Architecture / Scope         | General profile-driven                              | Reusable YAML/JSON profile maps sheets, headers, columns, filters + ready-made profile for `input/` files                                                                         |
| 3   | Matching & Keys              | Normalized ID + duplicates + optional fuzzy hints   | Trim/uppercase/strip spaces (`MF 970` == `MF974`); flag duplicate IDs separately; optional fuzzy name match hints only (never auto-merge)                                         |
| 4   | Filtering Rules              | Interactive UI selection + saved profiles           | UI shows sheet names, auto-grouped layouts (raw row preview to pick header row + per-sheet override), headers, and unique category/tag values; saves/loads JSON/YAML profiles     |
| 5   | Anomalies & Prices           | Missing, duplicates, exact price/qty only           | No text-field diffs (user/name/location); exact numeric comparison (tolerance `0.0`); keep name/sheet/row as report context only                                                  |
| 6   | Output & Interface           | PySide6 (Qt) desktop GUI + **`.csv` export only**   | Native Windows window with live virtualized preview; single flat `.csv` (`utf-8-sig` for Romanian diacritics in Excel) with anomaly type + context columns                        |
| 7   | Tech Stack                   | Python 3.13 + `fastexcel` + `polars` + `PySide6`    | Free/OSS (LGPLv3 for Qt); see [[Performance and Tech Stack]]                                                                                                                      |
| 8   | Edge Cases (Blank / Dup IDs) | Skip blank IDs (count reported); hold duplicate IDs | Blank-ID rows skipped & counted (avoids `TOTAL-CASARE` noise); duplicate IDs flagged per row as `DUPLICATE_IN_A` / `DUPLICATE_IN_B` and excluded from price/qty diff until unique |
| 9   | Launch / Packaging           | `.venv` + `run.bat` launcher                        | Fast iteration now; can bundle standalone `.exe` via PyInstaller later                                                                                                            |
| 10  | Localization (i18n)          | **Română / English** toggle button                  | Switches both UI text and exported CSV headers/anomaly labels; internal code stays 100% English                                                                                   |
| 11  | Code Style                   | English code, minimal *why* comments                | Comment rarely — only when code is abstract/non-obvious, never *what* it does                                                                                                     |
| 12  | Tab 4 Sort & Column Filters  | Left-click sort + right-click menu + drag-hide      | Non-overlapping blue sort arrow on left-click, right-click filter/sort/autofit popup, drag border to hide (`▾` triangle to restore), Autofit Columns button, CSV exports visible rows & columns |
| 13  | Run Modes & XLS Export       | **Run ▾** (`Find Anomalies` / `Find Similarities`) + `.xls` | `Find Similarities` returns strict exact matches (same ID, identical price/qty); exports default to `exports/` in both `.csv` and `.xls` (`xlwt`) |

## Implementation Details (Defaults)
- Decimal parsing: strip spaces/currency, handle both dot and comma decimals safely.
- Optional fuzzy name hints (`rapidfuzz`, MIT license) toggleable in UI so zero-overhead exact mode stays instant.
- Report CSV encoding: `utf-8-sig` (Excel-friendly for Romanian diacritics).
