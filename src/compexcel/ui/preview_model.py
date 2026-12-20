from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QBrush, QColor

from compexcel.compare import AnomalyRow
from compexcel.i18n import anomaly_label, csv_headers
from compexcel.layout import col_index_to_letter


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
}


class AnomalyTableModel(QAbstractTableModel):
    def __init__(self, lang: str = "en", parent=None) -> None:
        super().__init__(parent)
        self._lang = lang
        self._all_rows: list[AnomalyRow] = []
        self._visible: list[AnomalyRow] = []
        self._type_filter: str = ""
        self._search_text: str = ""

    def set_rows(self, rows: list[AnomalyRow]) -> None:
        self._all_rows = rows
        self._rebuild_visible()

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self.beginResetModel()
        self.endResetModel()

    def set_filter(self, anomaly_type: str, search_text: str) -> None:
        self._type_filter = anomaly_type
        self._search_text = search_text.strip().lower()
        self._rebuild_visible()

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        out: list[AnomalyRow] = []
        needle = self._search_text
        atype = self._type_filter
        for row in self._all_rows:
            if atype and row.anomaly_type != atype:
                continue
            if needle:
                haystack = " ".join(row.as_tuple()).lower()
                if needle not in haystack:
                    continue
            out.append(row)
        self._visible = out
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
