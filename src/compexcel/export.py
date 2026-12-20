from __future__ import annotations

import csv
from pathlib import Path

from compexcel.compare import ComparisonResult
from compexcel.i18n import anomaly_label, csv_headers


def export_anomalies_csv(
    result: ComparisonResult,
    output_path: str | Path,
    lang: str = "en",
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # UTF-8 with BOM ensures Microsoft Excel opens Romanian diacritics without mojibake.
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(csv_headers(lang))
        for row in result.anomalies:
            values = list(row.as_tuple())
            values[0] = anomaly_label(lang, row.anomaly_type)
            writer.writerow(values)
    return path
