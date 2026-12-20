from __future__ import annotations

from dataclasses import dataclass
import re

import polars as pl

from compexcel.loader import WorkbookData


_NUM_RE = re.compile(r"^[+-]?\d+([.,]\d+)?$")


def col_index_to_letter(idx: int) -> str:
    result = []
    n = idx
    while n >= 0:
        result.append(chr(ord("A") + (n % 26)))
        n = (n // 26) - 1
    return "".join(reversed(result))


def _cell_str(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def _is_numeric_text(text: str) -> bool:
    return bool(text) and bool(_NUM_RE.match(text))


def _is_column_index_row(cells: list[str]) -> bool:
    non_empty = [c for c in cells if c]
    if len(non_empty) < 4:
        return False
    nums: list[int] = []
    for c in non_empty[:8]:
        try:
            f = float(c)
            if not f.is_integer():
                return False
            nums.append(int(f))
        except ValueError:
            return False
    return nums[0] in (0, 1) and all(nums[i] + 1 == nums[i + 1] for i in range(len(nums) - 1))


def detect_header_row(df: pl.DataFrame, max_scan: int = 12) -> int:
    if df.height == 0:
        return 0
    best_row = 0
    best_score = -1.0
    scan_limit = min(max_scan, df.height)

    for r in range(scan_limit):
        cells = [_cell_str(v) for v in df.row(r)]
        if _is_column_index_row(cells):
            continue
        non_empty = [c for c in cells if c]
        if not non_empty:
            continue
        text_cells = [c for c in non_empty if not _is_numeric_text(c)]
        unique_ratio = len(set(text_cells)) / max(len(non_empty), 1)
        score = len(text_cells) * (0.5 + 0.5 * unique_ratio)
        if score > best_score:
            best_score = score
            best_row = r
    return best_row


def detect_data_start_row(df: pl.DataFrame, header_row: int) -> int:
    if df.height == 0:
        return 0
    scan_end = min(header_row + 6, df.height)

    for r in range(header_row + 1, scan_end):
        cells = [_cell_str(v) for v in df.row(r)]
        if _is_column_index_row(cells):
            return min(r + 1, df.height)

    # Skip continuation sub-header rows directly under a merged header (e.g. STOCURI / Faptice).
    for r in range(header_row + 1, scan_end):
        cells = [_cell_str(v) for v in df.row(r)]
        non_empty = [c for c in cells if c]
        if not non_empty:
            continue
        has_number = any(_is_numeric_text(c) for c in non_empty)
        if has_number or len(non_empty) >= 4:
            return r
    return min(header_row + 1, df.height)


def extract_column_labels(df: pl.DataFrame, header_row: int, data_start_row: int) -> list[str]:
    ncols = df.width
    if ncols == 0:
        return []
    if df.height == 0:
        return [f"[{col_index_to_letter(c)}] Col {c + 1}" for c in range(ncols)]

    header_end = min(max(data_start_row, header_row + 1), df.height)
    header_rows: list[list[str]] = []
    for r in range(min(header_row, df.height - 1), header_end):
        cells = [_cell_str(v) for v in df.row(r)]
        if r > header_row and _is_column_index_row(cells):
            continue
        header_rows.append(cells)

    labels: list[str] = []
    for c in range(ncols):
        parts: list[str] = []
        for row_cells in header_rows:
            val = row_cells[c] if c < len(row_cells) else ""
            if val and val not in parts:
                parts.append(val)
        letter = col_index_to_letter(c)
        name = " / ".join(parts) if parts else f"Col {c + 1}"
        labels.append(f"[{letter}] {name}")
    return labels


@dataclass
class LayoutGroup:
    group_id: str
    sheets: list[str]
    header_row: int
    data_start_row: int
    column_labels: list[str]


def _layout_signature(
    df: pl.DataFrame, header_row: int, data_start_row: int
) -> tuple[int, int, int, tuple[str, ...]]:
    if df.height == 0:
        return (0, 0, 0, ())
    cells = [_cell_str(v) for v in df.row(min(header_row, df.height - 1))]
    first_non_empty = next((i for i, c in enumerate(cells) if c), 0)
    normalized = tuple(c.lower() for c in cells[:16])
    return (header_row, data_start_row, first_non_empty, normalized)


def group_sheets_by_layout(workbook: WorkbookData, sheet_names: list[str]) -> list[LayoutGroup]:
    buckets: dict[tuple[int, int, int, tuple[str, ...]], list[str]] = {}
    meta: dict[tuple[int, int, int, tuple[str, ...]], tuple[int, int, list[str]]] = {}

    for sname in sheet_names:
        df = workbook.get_sheet(sname)
        h_row = detect_header_row(df)
        d_row = detect_data_start_row(df, h_row)
        sig = _layout_signature(df, h_row, d_row)
        if sig not in buckets:
            buckets[sig] = []
            labels = extract_column_labels(df, h_row, d_row)
            meta[sig] = (h_row, d_row, labels)
        buckets[sig].append(sname)

    groups: list[LayoutGroup] = []
    for idx, (sig, sheets) in enumerate(buckets.items(), start=1):
        h_row, d_row, labels = meta[sig]
        groups.append(
            LayoutGroup(
                group_id=f"Group {idx}",
                sheets=sheets,
                header_row=h_row,
                data_start_row=d_row,
                column_labels=labels,
            )
        )
    return groups
