from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPen, QPolygon
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QStyleOptionHeader,
    QVBoxLayout,
)

from compexcel.i18n import tr
from compexcel.ui.preview_model import DIFF_COLUMNS


class FilterHeaderView(QHeaderView):
    sort_clicked = Signal(int)
    filter_clicked = Signal(int, QPoint)
    columns_visibility_changed = Signal()

    _RESIZE_MARGIN = 5
    _HIDE_THRESHOLD = 18
    _DEFAULT_RESTORE_WIDTH = 110

    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setSectionsClickable(True)
        # Allow dragging a column down to a sliver so release can hide it cleanly.
        self.setMinimumSectionSize(4)
        self._active_filters: set[int] = set()
        self._sort_specs: dict[int, str] = {}
        self._pressed_pos: QPoint | None = None
        self._resizing_col: int | None = None
        self._saved_widths: dict[int, int] = {}
        self.sectionResized.connect(self._on_section_resized)

    def set_state(self, active_filters: set[int], sort_specs: dict[int, str]) -> None:
        self._active_filters = set(active_filters)
        self._sort_specs = dict(sort_specs)
        self.viewport().update()

    def _on_section_resized(self, logical_index: int, old_size: int, new_size: int) -> None:
        if old_size > self._HIDE_THRESHOLD and new_size <= self._HIDE_THRESHOLD:
            self._saved_widths[logical_index] = old_size
        elif new_size > self._HIDE_THRESHOLD:
            self._saved_widths[logical_index] = new_size

    def hidden_columns(self) -> list[int]:
        return [c for c in range(self.count()) if self.isSectionHidden(c)]

    def visible_columns(self) -> list[int]:
        return [c for c in range(self.count()) if not self.isSectionHidden(c)]

    def hide_column(self, col: int) -> None:
        if 0 <= col < self.count() and not self.isSectionHidden(col):
            cur = self.sectionSize(col)
            if cur > self._HIDE_THRESHOLD:
                self._saved_widths[col] = cur
            self.setSectionHidden(col, True)
            self.columns_visibility_changed.emit()
            self.viewport().update()

    def unhide_columns(self, cols: list[int]) -> None:
        changed = False
        for col in cols:
            if 0 <= col < self.count() and self.isSectionHidden(col):
                self.setSectionHidden(col, False)
                restore_w = self._saved_widths.get(col, self._DEFAULT_RESTORE_WIDTH)
                self.resizeSection(col, max(restore_w, 60))
                changed = True
        if changed:
            self.columns_visibility_changed.emit()
            self.viewport().update()

    def show_all_columns(self) -> None:
        self.unhide_columns(self.hidden_columns())

    def _hidden_gap_markers(self) -> list[tuple[QRect, list[int]]]:
        n = self.count()
        if n == 0:
            return []
        markers: list[tuple[QRect, list[int]]] = []
        i = 0
        while i < n:
            if not self.isSectionHidden(i):
                i += 1
                continue
            start = i
            while i < n and self.isSectionHidden(i):
                i += 1
            hidden_run = list(range(start, i))
            if i < n:
                anchor_x = self.sectionViewportPosition(i)
            elif start > 0:
                prev = start - 1
                anchor_x = self.sectionViewportPosition(prev) + self.sectionSize(prev)
            else:
                anchor_x = 8
            anchor_x = max(8, min(anchor_x, max(self.viewport().width() - 8, 8)))
            hit_rect = QRect(anchor_x - 8, 0, 16, 14)
            markers.append((hit_rect, hidden_run))
        return markers

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:
        painter.save()
        opt = QStyleOptionHeader()
        self.initStyleOption(opt)
        opt.rect = rect
        opt.section = logicalIndex
        opt.text = ""
        self.style().drawControl(QStyle.ControlElement.CE_HeaderSection, opt, painter, self)

        sort_mode = self._sort_specs.get(logicalIndex, "")
        has_sort = bool(sort_mode)
        sort_width = 24 if has_sort else 0
        text_rect = rect.adjusted(6, 0, -(6 + sort_width), 0)

        model = self.model()
        raw_text = ""
        if model is not None:
            val = model.headerData(logicalIndex, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
            raw_text = "" if val is None else str(val)

        if text_rect.width() > 4:
            elided = painter.fontMetrics().elidedText(
                raw_text, Qt.TextElideMode.ElideRight, text_rect.width()
            )
            painter.setPen(QPen(self.palette().text().color()))
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                elided,
            )

        if has_sort and rect.width() >= 24:
            marker = (
                "▲"
                if sort_mode == "asc"
                else ("|▼|" if sort_mode == "abs_desc" else "▼")
            )
            sort_rect = QRect(rect.right() - sort_width - 2, rect.top(), sort_width, rect.height())
            painter.setPen(QPen(QColor(70, 155, 255)))
            painter.drawText(sort_rect, Qt.AlignmentFlag.AlignCenter, marker)

        if logicalIndex in self._active_filters:
            painter.fillRect(
                QRect(rect.left() + 1, rect.bottom() - 2, max(rect.width() - 2, 0), 3),
                QColor(52, 120, 214),
            )
        painter.restore()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        markers = self._hidden_gap_markers()
        if not markers:
            return
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(70, 155, 255)))
        for hit_rect, _ in markers:
            cx = hit_rect.center().x()
            tri = QPolygon([QPoint(cx - 5, 1), QPoint(cx + 5, 1), QPoint(cx, 9)])
            painter.drawPolygon(tri)
        painter.end()

    def _resize_handle_col(self, pos: QPoint) -> int | None:
        for col in self.visible_columns():
            right_edge = self.sectionViewportPosition(col) + self.sectionSize(col)
            if abs(pos.x() - right_edge) <= self._RESIZE_MARGIN:
                return col
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        if event.button() == Qt.MouseButton.RightButton:
            idx = self.logicalIndexAt(pos)
            if idx >= 0:
                self.filter_clicked.emit(idx, event.globalPosition().toPoint())
            return

        if event.button() == Qt.MouseButton.LeftButton:
            for hit_rect, hidden_run in self._hidden_gap_markers():
                if hit_rect.contains(pos):
                    self.unhide_columns(hidden_run)
                    return

            self._pressed_pos = pos
            self._resizing_col = self._resize_handle_col(pos)

        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        resizing_col = self._resizing_col
        pressed_pos = self._pressed_pos
        self._resizing_col = None
        self._pressed_pos = None

        super().mouseReleaseEvent(event)

        if event.button() != Qt.MouseButton.LeftButton:
            return

        if resizing_col is not None:
            if not self.isSectionHidden(resizing_col) and self.sectionSize(resizing_col) <= self._HIDE_THRESHOLD:
                self.hide_column(resizing_col)
            return

        if pressed_pos is not None:
            pos = event.position().toPoint()
            if (pos - pressed_pos).manhattanLength() <= 4:
                idx = self.logicalIndexAt(pos)
                if idx >= 0:
                    self.sort_clicked.emit(idx)


class ColumnFilterPopup(QDialog):
    def __init__(
        self,
        col: int,
        values: list[tuple[str, str, int]],
        current_allowed: set[str] | None,
        lang: str,
        has_hidden_cols: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setMinimumWidth(240)
        self.resize(265, 400)

        self.chosen_sort: str | None = None
        self.chosen_allowed: set[str] | None = None
        self.requested_autofit: bool = False
        self.requested_show_all: bool = False
        self._all_raw_values: set[str] = {raw for raw, _, _ in values}
        self._applied = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        btn_asc = QPushButton(tr(lang, "col_sort_asc"))
        btn_desc = QPushButton(tr(lang, "col_sort_desc"))
        btn_asc.clicked.connect(lambda: self._pick_sort("asc"))
        btn_desc.clicked.connect(lambda: self._pick_sort("desc"))
        layout.addWidget(btn_asc)
        layout.addWidget(btn_desc)

        if col in DIFF_COLUMNS:
            btn_abs = QPushButton(tr(lang, "col_sort_abs_desc"))
            btn_abs.clicked.connect(lambda: self._pick_sort("abs_desc"))
            layout.addWidget(btn_abs)

        btn_clear_sort = QPushButton(tr(lang, "col_sort_clear"))
        btn_clear_sort.clicked.connect(lambda: self._pick_sort(""))
        layout.addWidget(btn_clear_sort)

        btn_autofit = QPushButton(tr(lang, "autofit_col"))
        btn_autofit.clicked.connect(self._pick_autofit)
        layout.addWidget(btn_autofit)

        if has_hidden_cols:
            btn_show_all = QPushButton(tr(lang, "show_all_cols"))
            btn_show_all.clicked.connect(self._pick_show_all)
            layout.addWidget(btn_show_all)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr(lang, "col_filter_search"))
        self.search_edit.textChanged.connect(self._filter_list)
        layout.addWidget(self.search_edit)

        sel_row = QHBoxLayout()
        btn_all = QPushButton(tr(lang, "select_all"))
        btn_none = QPushButton(tr(lang, "select_none"))
        btn_all.clicked.connect(lambda: self._set_visible_checked(True))
        btn_none.clicked.connect(lambda: self._set_visible_checked(False))
        sel_row.addWidget(btn_all)
        sel_row.addWidget(btn_none)
        layout.addLayout(sel_row)

        self.list_widget = QListWidget()
        for raw, disp, count in values:
            item = QListWidgetItem(f"{disp} ({count})")
            item.setData(Qt.ItemDataRole.UserRole, raw)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = True if current_allowed is None else (raw in current_allowed)
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.list_widget.addItem(item)
        layout.addWidget(self.list_widget, 1)

        footer = QHBoxLayout()
        btn_apply = QPushButton(tr(lang, "col_filter_apply"))
        btn_cancel = QPushButton(tr(lang, "col_filter_cancel"))
        btn_apply.clicked.connect(self._on_apply)
        btn_cancel.clicked.connect(self.reject)
        footer.addWidget(btn_apply)
        footer.addWidget(btn_cancel)
        layout.addLayout(footer)

    @property
    def applied_filter(self) -> bool:
        return self._applied

    def _pick_sort(self, mode: str) -> None:
        self.chosen_sort = mode
        self.accept()

    def _pick_autofit(self) -> None:
        self.requested_autofit = True
        self.accept()

    def _pick_show_all(self) -> None:
        self.requested_show_all = True
        self.accept()

    def _filter_list(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            item.setHidden(bool(needle) and needle not in item.text().lower())

    def _set_visible_checked(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if not item.isHidden():
                item.setCheckState(state)

    def _on_apply(self) -> None:
        checked: set[str] = set()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                checked.add(str(item.data(Qt.ItemDataRole.UserRole)))
        self.chosen_allowed = None if checked == self._all_raw_values else checked
        self._applied = True
        self.accept()
