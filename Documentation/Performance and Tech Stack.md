# Performance and Tech Stack

> Back to [[Index]] | Related: [[Rules and Goals]], [[Input Files]].

## Local Environment
- **Python:** `3.13.7` (installed)
  - Already installed: `polars 1.39.3`, `pandas 3.0.2`, `typer`, `rich`, `tabulate`, `PyYAML`, `pydantic`, `pyinstaller`, `Nuitka`
  - Not installed yet: `fastexcel`, `python-calamine`, `xlrd`, `openpyxl`
  - **`.venv` created & installed:** `fastexcel 0.22.0`, `polars 2.2.0`
  - **Planned UI:** `PySide6` (Qt, LGPLv3) — native Windows desktop app with virtualized `QAbstractTableModel` for smooth rendering of thousands of rows.
- **.NET SDK:** `10.0.403` (installed)
- **Not installed:** Node.js, Rust (`rustc`), Go

## Key Finding: Reading `.xls` Fast
The sample files in [[Input Files]] are legacy **`.xls`** (BIFF8), NOT `.xlsx`.
- `openpyxl` -> **cannot read `.xls`** (and is slow on large files).
- `xlrd` (v2+) -> reads `.xls` only, pure Python (slower, no `.xlsx`).
- **`python-calamine`** (Rust-backed) -> reads `.xls`, `.xlsx`, `.xlsm`, `.xlsb`, `.ods` **5x–10x faster** than pure Python; works with `pandas.read_excel(..., engine="calamine")`.
- **`fastexcel` + `polars`** (Rust `calamine` + Apache Arrow) -> **10x–20x faster** read + vectorized joins/diffs with low RAM overhead.

## Comparison Complexity
For thousands to hundreds of thousands of rows:
- Never use row-by-row nested loops (`O(n * m)`).
- Use hash-based joins / DataFrame merges (`O(n + m)`).
- Normalize keys and numeric values once up front (trim whitespace, unify case, normalize decimal separators).

## Caveats
- `calamine` / `fastexcel` are **read-only** and return **cached values** (not raw formulas or styling). That's ideal for data/price anomaly checks and outputting `.csv` or `.md`.
- Always load sheets with `dtypes="string"` (and cast numeric columns explicitly after cleanup): real `.xls` input contains `#NAME?` cell errors (e.g., `Cont 2132`) that crash strict type inference.
- Confirmed speed on File A: **~1.4s** initial workbook open/parse + **~1 ms** per additional sheet (`fastexcel 0.22.0` + `polars 2.2.0`).
- Full end-to-end comparison of both real `.xls` files (`4,675` vs `4,754` items): **~360 ms** total.
- `.NET` is also available (e.g., `ExcelDataReader` supports `.xls` & `.xlsx` fast), if a native Windows GUI/CLI is ever preferred.
