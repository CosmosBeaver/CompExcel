# User Guide

> Practical recipes for searching anomalies and filtering Excel files in CompExcel.
> Back to [[Index]] | See also: [[Architecture]], [[Input Files]].

## Quick Start
1. Double-click `run.bat` to open the desktop app.
2. Click **Română / English** in the top-right corner anytime — both the UI and exported `.csv` follow the active language.
3. **Option A (Starter Profile):** In Tab **1. Files & Profile**, click **Load Profile...** -> pick `profiles/inventory_sample.yaml`. Both sample `.xls` files, sheets, and column mappings load automatically.
4. **Option B (Any 2 Excel Files):** Browse **File A** and **File B**, then click **Load Workbooks**.
5. Go to Tab **4. Compare & Export CSV** -> click **Run ▾** (`Rulează ▾`) -> choose **Find Anomalies** (`Găsește Anomalii`) or **Find Similarities** (`Găsește Similitudini`) -> click **Export CSV...** or **Export XLS...**.

---

## Common Search Recipes

### 0. Find Exact Similarities (Items Present in Both Files with Matching Price & Quantity)
- **Tab 4:** Click **Run ▾** → **Find Similarities** (`Găsește Similitudini`).
- Shows every unique item that appears in **both** files with identical price and quantity (highlighted in soft green).
- **Export CSV / XLS** defaults to `exports/similarities.csv` / `exports/similarities.xls` with the currently visible filtered/sorted rows and columns.

### 1. Find Items with Different Prices or Quantities
- **Tab 2 (Sheets & Layout):** Ensure both files map **ID**, **Price**, and (optionally) **Quantity**.
  - *Tip:* Click a row in the preview to set **Header Row** (blue); **Shift+Click** to set **Data Start Row** (green).
- **Tab 4 (Compare & Export CSV):** Run comparison, then set **Filter Anomaly Type** to:
  - `Price mismatch` / `Diferență de preț`
  - `Quantity mismatch` / `Diferență de cantitate`
  - `Price & quantity mismatch` / `Diferență de preț și cantitate`
- Check the `Price Diff (B - A)` column for exact `Decimal` differences.

### 2. Find Missing Items (Only in A or Only in B)
- **Tab 4:** Set **Filter Anomaly Type** to:
  - `Missing in File B` / `Lipsă în Fișierul B` (items in File A not found in File B)
  - `Missing in File A` / `Lipsă în Fișierul A` (items in File B not found in File A)
- **Tip — Catch Renamed/Recoded Items:** In **Tab 3 (Smart Filters)**, enable **fuzzy name suggestions** (e.g., `80%` threshold) before running. The `Possible Match Hint` column will suggest likely matches by name without auto-merging them.

### 3. Find Duplicate Inventory Numbers
- **Tab 4:** Filter by `Duplicate ID in File A` or `Duplicate ID in File B`.
- Every duplicate occurrence is listed with its sheet and exact Excel row number. Duplicates are held out of price/qty comparisons until resolved.

### 4. Compare Only Specific Sheets (e.g., Only `Ob inv` or Only `Cont 2132`)
- **Tab 2 (Sheets & Layout):** Click **Clear All** under a file's sheet list, then check only the sheets you want.
- Layout groups update automatically (e.g., `Cont *` sheets stay grouped; `Ob inv` stays in its own group because it is shifted 2 columns right).
- Need a custom tweak on one sheet only? Check **Edit individual sheet instead of group**.

### 5. Compare Only Items with a Specific Tag / Category (e.g., `Obiect de inventar`, `DFCB`, or a Specific Account)
1. **Tab 2:** In **Tag / Category Columns**, check the column(s) you want to filter by (e.g., `[AE] Tip` or `[AG] Cont` in File B, `[T] Locatia` in File A).
2. **Tab 3 (Smart Filters):** Click **Scan Tag Values**.
3. Uncheck categories you want to exclude (or keep only the ones you want checked).
4. **Tab 4:** Click **Run Comparison**.

### 6. Filter by ID Prefix or Keyword (e.g., Only `MF` or Only `OB`, Exclude `CASARE`)
- **Tab 3 (Smart Filters):**
  - **ID Prefixes:** type `MF` or `OB, SF` (comma-separated; spaces are normalized automatically, so `MF 970` and `MF974` both match `MF`).
  - **ID Must Contain:** narrow to IDs containing a specific substring.
  - **Exclude ID Containing:** drop unwanted IDs matching a substring.

### 7. Sort, Filter, Autofit & Hide Columns
- **Multi-column sort (Left-Click):** Left-click any column header to cycle **Ascending (`▲`) → Descending (`▼`) → Off** (blue indicator, never overlaps text). You can sort multiple columns at the same time — priority runs **from left to right** (e.g., sort `Anomaly Type` + `Price Diff` to group by anomaly type and order by price difference within each group). Numeric columns (`Price`, `Price Diff`, `Quantity`, `Row`) sort numerically with blank cells always at the bottom.
- **Filter & column actions (Right-Click):** Right-click any column header to open its menu:
  - Searchable unique-values checklist with counts (active filtered columns show a subtle blue bottom accent bar)
  - Quick sort buttons (including **Sort by `|Diff|`** on `Price Diff` / `Qty Diff`)
  - **Autofit Column** & **Show All Columns**
- **Autofit All Columns:** Click **Autofit Columns** (`Potrivește Coloanele`) next to the anomaly filter dropdown to fit every visible column to its text.
- **Hide / Unhide Columns:** Drag a column's right border into its neighbor to hide it. A small blue downward triangle (`▾`) appears at the top between the adjacent visible columns — click it to restore all hidden columns in that gap.
- **Export CSV / Export XLS:** Both buttons default to `exports/` and export the **currently visible rows, sort order, and visible columns** (hidden columns are omitted). `.xls` exports include a bold frozen header row, auto-fitted column widths, and real numeric cells for prices/quantities.

### 8. Save Your Setup for Reuse
- **Tab 1:** Click **Save Profile...** (`.yaml` or `.json`) to save your chosen files, sheets, column mappings, tag filters, and language so you never configure them twice.
