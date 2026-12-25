from __future__ import annotations

from collections import Counter
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QBrush, QColor

from compexcel.compare import AnomalyRow
from compexcel.i18n import anomaly_label, csv_headers, tr
from compexcel.layout import col_index_to_letter


NUMERIC_COLUMNS: frozenset[int] = frozenset({6, 7, 8, 9, 10, 11, 13, 15})
DIFF_COLUMNS: frozenset[int] = frozenset({8, 11})


def _to_decimal(text: str) -> Decimal | None:
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


class RawPreviewModel(QAbstractTableModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._rows: list[list[str]] = []
        self._col_count: int = 0
        self._header_row: int = 0
        self._data_start_row: int = 1

    def set_data(self, rows: list[list[str]], header_row: int, data_start_row: int) -> None:
        self.beginResetModel()
        self._rows = rows
        self._col_count = max((len(r) for r in rows), default=0)
        self._header_row = header_row
        self._data_start_row = data_start_row
        self.endResetModel()

    def set_markers(self, header_row: int, data_start_row: int) -> None:
        self._header_row = header_row
        self._data_start_row = data_start_row
        if self._rows and self._col_count:
            top_left = self.index(0, 0)
            bottom_right = self.index(len(self._rows) - 1, self._col_count - 1)
            self.dataChanged.emit(top_left, bottom_right, [Qt.ItemDataRole.BackgroundRole])

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else self._col_count

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return col_index_to_letter(section)
        return str(section + 1)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r, c = index.row(), index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            row = self._rows[r]
            return row[c] if c < len(row) else ""
        if role == Qt.ItemDataRole.BackgroundRole:
            if r == self._header_row:
                return QBrush(QColor(210, 232, 255))
            if r == self._data_start_row:
                return QBrush(QColor(215, 245, 220))
        if role == Qt.ItemDataRole.ForegroundRole:
            if r in (self._header_row, self._data_start_row):
                return QBrush(QColor(20, 20, 20))
        return None


_ANOMALY_COLORS: dict[str, QColor] = {
    "MISSING_IN_B": QColor(255, 232, 232),
    "MISSING_IN_A": QColor(255, 232, 232),
    "PRICE_MISMATCH": QColor(255, 244, 214),
    "QTY_MISMATCH": QColor(255, 244, 214),
    "PRICE_AND_QTY_MISMATCH": QColor(255, 228, 196),
    "DUPLICATE_IN_A": QColor(238, 226, 255),
    "DUPLICATE_IN_B": QColor(238, 226, 255),
    "EXACT_MATCH": QColor(222, 245, 226),
}


class AnomalyTableModel(QAbstractTableModel):
    def __init__(self, lang: str = "en", parent=None) -> None:
        super().__init__(parent)
        self._lang = lang
        self._all_rows: list[AnomalyRow] = []
        self._visible: list[AnomalyRow] = []
        self._type_filter: str = ""
        self._search_text: str = ""
        self._col_filters: dict[int, set[str]] = {}
        self._sort_specs: dict[int, str] = {}

    def set_rows(self, rows: list[AnomalyRow]) -> None:
        self._all_rows = rows
        self._col_filters.clear()
        self._sort_specs.clear()
        self._rebuild_visible()

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self.beginResetModel()
        self.endResetModel()

    def set_filter(self, anomaly_type: str, search_text: str) -> None:
        self._type_filter = anomaly_type
        self._search_text = search_text.strip().lower()
        self._rebuild_visible()

    def set_column_filter(self, col: int, allowed: set[str] | None) -> None:
        if allowed is None:
            self._col_filters.pop(col, None)
        else:
            self._col_filters[col] = set(allowed)
        self._rebuild_visible()

    def get_column_filter(self, col: int) -> set[str] | None:
        return self._col_filters.get(col)

    def active_filter_columns(self) -> set[int]:
        return set(self._col_filters.keys())

    @property
    def sort_specs(self) -> dict[int, str]:
        return dict(self._sort_specs)

    def cycle_sort(self, col: int) -> None:
        current = self._sort_specs.get(col)
        if current is None:
            self._sort_specs[col] = "asc"
        elif current == "asc":
            self._sort_specs[col] = "desc"
        else:
            self._sort_specs.pop(col, None)
        self._rebuild_visible()

    def set_sort(self, col: int | None, mode: str) -> None:
        if col is None:
            self._sort_specs.clear()
        elif not mode:
            self._sort_specs.pop(col, None)
        else:
            self._sort_specs[col] = mode
        self._rebuild_visible()

    def clear_all_filters(self) -> None:
        self._type_filter = ""
        self._search_text = ""
        self._col_filters.clear()
        self._sort_specs.clear()
        self._rebuild_visible()

    def visible_rows(self) -> list[AnomalyRow]:
        return list(self._visible)

    def total_count(self) -> int:
        return len(self._all_rows)

    def shown_count(self) -> int:
        return len(self._visible)

    def _matches_filters(self, row: AnomalyRow, skip_col: int | None = None) -> bool:
        if self._type_filter and row.anomaly_type != self._type_filter:
            return False
        values = row.as_tuple()
        for col_idx, allowed in self._col_filters.items():
            if col_idx == skip_col:
                continue
            val = values[col_idx] if col_idx < len(values) else ""
            if val not in allowed:
                return False
        if self._search_text:
            haystack = " ".join(values).lower()
            if self._search_text not in haystack:
                return False
        return True

    def unique_values_for_column(self, col: int) -> list[tuple[str, str, int]]:
        counts: Counter[str] = Counter()
        for row in self._all_rows:
            if not self._matches_filters(row, skip_col=col):
                continue
            values = row.as_tuple()
            raw = values[col] if col < len(values) else ""
            counts[raw] += 1

        blank_lbl = tr(self._lang, "col_filter_blank")
        entries: list[tuple[str, str, int]] = []
        for raw, cnt in counts.items():
            if col == 0:
                disp = anomaly_label(self._lang, raw) if raw else blank_lbl
            else:
                disp = raw if raw else blank_lbl
            entries.append((raw, disp, cnt))

        if col in NUMERIC_COLUMNS:
            def _num_key(item: tuple[str, str, int]):
                d = _to_decimal(item[0])
                return (0, d, "") if d is not None else (1, Decimal("0"), item[1].lower())
            entries.sort(key=_num_key)
        else:
            entries.sort(key=lambda item: (item[0] == "", item[1].lower()))
        return entries

    def _sort_by_column(self, rows: list[AnomalyRow], col: int, mode: str) -> list[AnomalyRow]:
        non_blank: list[AnomalyRow] = []
        blank: list[AnomalyRow] = []
        for r in rows:
            vals = r.as_tuple()
            raw = vals[col] if col < len(vals) else ""
            if raw == "":
                blank.append(r)
            else:
                non_blank.append(r)

        reverse = mode in ("desc", "abs_desc")
        if col in NUMERIC_COLUMNS:
            def _key(r: AnomalyRow):
                raw = r.as_tuple()[col]
                d = _to_decimal(raw)
                if d is None:
                    return (1, Decimal("0"), raw.lower())
                val = abs(d) if mode == "abs_desc" else d
                return (0, val, "")
            non_blank.sort(key=_key, reverse=reverse)
        elif col == 0:
            non_blank.sort(
                key=lambda r: anomaly_label(self._lang, r.anomaly_type).lower(),
                reverse=reverse,
            )
        else:
            non_blank.sort(key=lambda r: r.as_tuple()[col].lower(), reverse=reverse)

        # Keep blank cells at the bottom regardless of sort direction.
        return non_blank + blank

    def _sort_rows(self, rows: list[AnomalyRow]) -> list[AnomalyRow]:
        if not self._sort_specs:
            return rows
        # Apply stable sorts right-to-left so leftmost sorted columns have highest priority.
        result = rows
        for col in sorted(self._sort_specs.keys(), reverse=True):
            result = self._sort_by_column(result, col, self._sort_specs[col])
        return result

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        filtered = [row for row in self._all_rows if self._matches_filters(row)]
        self._visible = self._sort_rows(filtered)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._visible)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(csv_headers(self._lang))

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            headers = csv_headers(self._lang)
            return headers[section] if section < len(headers) else ""
        return str(section + 1)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self._visible[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            values = row.as_tuple()
            if col == 0:
                return anomaly_label(self._lang, row.anomaly_type)
            return values[col] if col < len(values) else ""
        if role == Qt.ItemDataRole.BackgroundRole:
            color = _ANOMALY_COLORS.get(row.anomaly_type)
            if color is not None:
                return QBrush(color)
        if role == Qt.ItemDataRole.ForegroundRole:
            if row.anomaly_type in _ANOMALY_COLORS:
                return QBrush(QColor(20, 20, 20))
        return None
