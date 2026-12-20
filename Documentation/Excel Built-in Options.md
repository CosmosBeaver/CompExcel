# Excel Built-in Options

> Back to [[Index]] | Compare with: [[Open Source Alternatives]].

## 1. Spreadsheet Compare (Inquire Add-in)
Standalone Windows app bundled with Microsoft 365 Enterprise / Office Pro Plus.
- **Good for:** Forensic cell-by-cell audit, formulas, VBA, visual diff.
- **Limitations:**
  - Windows **Enterprise/Pro Plus only** (not in Consumer M365, Mac, or Web).
  - Poor with large workbooks (slow, freezes, or crashes on heavy sheets).
  - No smart item filtering (tags / key-based matching) or clean CSV/MD anomaly export.
  - Password/encryption issues; ignores some data validation changes.
  - Compares by **cell coordinate**, not by item identity (shifted rows break it).

## 2. Power Query (Merge / Join)
Built-in ETL tool in Excel (Data -> Get Data).
- **Good for:** Repeatable, table-based comparison by unique key.
- **Limitations:**
  - Requires clean **tabular structure** and a reliable unique key.
  - Breaks silently on mismatched headers, types, trailing spaces, or `null` vs `""`.
  - Ignores formulas/formatting (only evaluated values).
  - Awkward to configure for messy multi-sheet inventory reports or ad-hoc tag filters.
  - No direct Markdown report export; tied to Excel desktop.

## 3. Formulas (`XLOOKUP`, `INDEX/MATCH`, `SUMIFS`)
- Works for quick ad-hoc checks, but fragile across thousands of rows, messy `.xls` layouts, and multi-sheet lookups.

## Takeaway
Excel's built-in tools either require Enterprise licensing and compare coordinates (**Spreadsheet Compare**) or need heavy manual cleanup and lack flexible CSV/MD anomaly reporting (**Power Query**). This justifies a dedicated tool or script — see [[Rules and Goals]].
