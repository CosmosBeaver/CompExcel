from __future__ import annotations

from collections.abc import Sequence
import csv
from pathlib import Path

import xlwt

from compexcel.compare import AnomalyRow, ComparisonResult
from compexcel.i18n import anomaly_label, csv_headers


_NUMERIC_EXPORT_COLS: frozenset[int] = frozenset({6, 7, 8, 9, 10, 11, 13, 15})
_XLS_MAX_DATA_ROWS = 65535


def export_anomalies_csv(
    result: ComparisonResult | Sequence[AnomalyRow],
    output_path: str | Path,
    lang: str = "en",
    visible_columns: Sequence[int] | None = None,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = result.anomalies if isinstance(result, ComparisonResult) else result
    all_headers = csv_headers(lang)
    cols = list(visible_columns) if visible_columns is not None else list(range(len(all_headers)))

    # UTF-8 with BOM ensures Microsoft Excel opens Romanian diacritics without mojibake.
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([all_headers[c] for c in cols])
        for row in rows:
            values = list(row.as_tuple())
            values[0] = anomaly_label(lang, row.anomaly_type)
            writer.writerow([values[c] for c in cols])
    return path


def export_anomalies_xls(
    result: ComparisonResult | Sequence[AnomalyRow],
    output_path: str | Path,
    lang: str = "en",
    visible_columns: Sequence[int] | None = None,
    sheet_base_name: str | None = None,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(result.anomalies if isinstance(result, ComparisonResult) else result)
    all_headers = csv_headers(lang)
    cols = list(visible_columns) if visible_columns is not None else list(range(len(all_headers)))

    wb = xlwt.Workbook(encoding="utf-8")
    header_style = xlwt.easyxf(
        "font: bold on; pattern: pattern solid, fore_colour pale_blue; "
        "borders: bottom thin;"
    )

    base_name = sheet_base_name or ("Anomalii" if lang == "ro" else "Anomalies")
    chunks = [
        rows[i : i + _XLS_MAX_DATA_ROWS]
        for i in range(0, max(len(rows), 1), _XLS_MAX_DATA_ROWS)
    ]

    for chunk_idx, chunk in enumerate(chunks, start=1):
        sheet_name = base_name if chunk_idx == 1 else f"{base_name}_{chunk_idx}"
        ws = wb.add_sheet(sheet_name)
        ws.set_panes_frozen(True)
        ws.set_horz_split_pos(1)

        col_widths = [len(all_headers[c]) for c in cols]
        for out_c, src_c in enumerate(cols):
            ws.write(0, out_c, all_headers[src_c], header_style)

        for r_idx, row in enumerate(chunk, start=1):
            values = list(row.as_tuple())
            values[0] = anomaly_label(lang, row.anomaly_type)
            for out_c, src_c in enumerate(cols):
                raw = values[src_c]
                if len(raw) > col_widths[out_c]:
                    col_widths[out_c] = min(len(raw), 55)
                if raw and src_c in _NUMERIC_EXPORT_COLS:
                    try:
                        ws.write(r_idx, out_c, float(raw))
                        continue
                    except ValueError:
                        pass
                ws.write(r_idx, out_c, raw)

        for out_c, width in enumerate(col_widths):
            # xlwt width unit is 1/256th of a standard character width.
            ws.col(out_c).width = min((width + 4) * 256, 55 * 256)

    wb.save(str(path))
    return path
