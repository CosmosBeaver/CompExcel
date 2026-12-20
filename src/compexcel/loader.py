from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import fastexcel
import polars as pl


@dataclass
class WorkbookData:
    path: str
    sheet_names: list[str]
    _reader: fastexcel.ExcelReader = field(repr=False)
    _cache: dict[str, pl.DataFrame] = field(default_factory=dict, repr=False)

    @property
    def filename(self) -> str:
        return Path(self.path).name

    def get_sheet(self, sheet_name: str) -> pl.DataFrame:
        if sheet_name not in self._cache:
            # Force string dtype so formula error cells like #NAME? never abort sheet loading.
            sheet = self._reader.load_sheet(sheet_name, header_row=None, dtypes="string")
            df = sheet.to_polars()
            rename_map = {old: f"col_{i}" for i, old in enumerate(df.columns)}
            self._cache[sheet_name] = df.rename(rename_map)
        return self._cache[sheet_name]

    def row_count(self, sheet_name: str) -> int:
        return self.get_sheet(sheet_name).height

    def preview_rows(self, sheet_name: str, limit: int = 12) -> list[list[str]]:
        df = self.get_sheet(sheet_name).head(limit)
        return [["" if v is None else str(v) for v in row] for row in df.iter_rows()]


def load_workbook(path: str | Path) -> WorkbookData:
    resolved = str(Path(path).resolve())
    reader = fastexcel.read_excel(resolved)
    return WorkbookData(
        path=resolved,
        sheet_names=list(reader.sheet_names),
        _reader=reader,
    )
