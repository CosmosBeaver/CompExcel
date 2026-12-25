from __future__ import annotations

from pathlib import Path
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from compexcel.compare import (
    ComparisonResult,
    compare_sides,
    discover_tag_values,
    extract_side_items,
)
from compexcel.export import export_anomalies_csv, export_anomalies_xls
from compexcel.i18n import ANOMALY_LABELS, anomaly_label, tr
from compexcel.layout import (
    LayoutGroup,
    detect_data_start_row,
    detect_header_row,
    extract_column_labels,
    group_sheets_by_layout,
)
from compexcel.loader import WorkbookData, load_workbook
from compexcel.profile import (
    ColumnMapping,
    ComparisonProfile,
    FileSideConfig,
    FilterConfig,
    SheetLayoutConfig,
    load_profile,
    save_profile,
)
from compexcel.ui.filter_header import ColumnFilterPopup, FilterHeaderView
from compexcel.ui.preview_model import AnomalyTableModel, RawPreviewModel


def _clone_layout(cfg: SheetLayoutConfig) -> SheetLayoutConfig:
    return SheetLayoutConfig(
        header_row=cfg.header_row,
        data_start_row=cfg.data_start_row,
        mapping=ColumnMapping(
            id_col=cfg.mapping.id_col,
            price_col=cfg.mapping.price_col,
            qty_col=cfg.mapping.qty_col,
            name_col=cfg.mapping.name_col,
            tag_cols=list(cfg.mapping.tag_cols),
        ),
    )


class SideLayoutWidget(QGroupBox):
    def __init__(self, side_key: str, lang: str = "en", parent=None) -> None:
        super().__init__(parent)
        self.side_key = side_key
        self._lang = lang
        self.workbook: WorkbookData | None = None
        self._groups: list[LayoutGroup] = []
        self._layouts: dict[str, SheetLayoutConfig] = {}
        self._updating = False

        root = QVBoxLayout(self)

        self.sheets_lbl = QLabel()
        root.addWidget(self.sheets_lbl)

        btn_row = QHBoxLayout()
        self.btn_all = QPushButton()
        self.btn_none = QPushButton()
        self.btn_all.clicked.connect(lambda: self._set_all_sheets(True))
        self.btn_none.clicked.connect(lambda: self._set_all_sheets(False))
        btn_row.addWidget(self.btn_all)
        btn_row.addWidget(self.btn_none)
        btn_row.addStretch()
        root.addLayout(btn_row)

        self.sheet_list = QListWidget()
        self.sheet_list.setMaximumHeight(130)
        self.sheet_list.itemChanged.connect(self._on_sheet_selection_changed)
        root.addWidget(self.sheet_list)

        group_row = QHBoxLayout()
        self.group_lbl = QLabel()
        self.target_combo = QComboBox()
        self.target_combo.currentIndexChanged.connect(self._on_target_changed)
        group_row.addWidget(self.group_lbl)
        group_row.addWidget(self.target_combo, 1)
        root.addLayout(group_row)

        self.chk_per_sheet = QCheckBox()
        self.chk_per_sheet.toggled.connect(self._rebuild_target_combo)
        root.addWidget(self.chk_per_sheet)

        row_ctrl = QHBoxLayout()
        self.header_lbl = QLabel()
        self.spin_header = QSpinBox()
        self.spin_header.setMinimum(1)
        self.spin_header.setMaximum(500)
        self.spin_header.valueChanged.connect(self._on_row_spin_changed)

        self.data_lbl = QLabel()
        self.spin_data = QSpinBox()
        self.spin_data.setMinimum(1)
        self.spin_data.setMaximum(500)
        self.spin_data.valueChanged.connect(self._on_row_spin_changed)

        row_ctrl.addWidget(self.header_lbl)
        row_ctrl.addWidget(self.spin_header)
        row_ctrl.addWidget(self.data_lbl)
        row_ctrl.addWidget(self.spin_data)
        row_ctrl.addStretch()
        root.addLayout(row_ctrl)

        self.hint_lbl = QLabel()
        self.hint_lbl.setWordWrap(True)
        root.addWidget(self.hint_lbl)

        self.preview_model = RawPreviewModel(self)
        self.preview_table = QTableView()
        self.preview_table.setModel(self.preview_model)
        self.preview_table.setMaximumHeight(180)
        self.preview_table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.preview_table.clicked.connect(self._on_preview_clicked)
        root.addWidget(self.preview_table)

        form = QFormLayout()
        self.lbl_id = QLabel()
        self.lbl_price = QLabel()
        self.lbl_qty = QLabel()
        self.lbl_name = QLabel()
        self.lbl_tags = QLabel()

        self.cmb_id = QComboBox()
        self.cmb_price = QComboBox()
        self.cmb_qty = QComboBox()
        self.cmb_name = QComboBox()
        for cmb in (self.cmb_id, self.cmb_price, self.cmb_qty, self.cmb_name):
            cmb.currentIndexChanged.connect(self._on_mapping_changed)

        self.tag_list = QListWidget()
        self.tag_list.setMaximumHeight(95)
        self.tag_list.itemChanged.connect(self._on_mapping_changed)

        form.addRow(self.lbl_id, self.cmb_id)
        form.addRow(self.lbl_price, self.cmb_price)
        form.addRow(self.lbl_qty, self.cmb_qty)
        form.addRow(self.lbl_name, self.cmb_name)
        form.addRow(self.lbl_tags, self.tag_list)
        root.addLayout(form)

        self.retranslate(lang)

    def retranslate(self, lang: str) -> None:
        self._lang = lang
        self.setTitle(tr(lang, "side_a_title" if self.side_key == "a" else "side_b_title"))
        self.sheets_lbl.setText(tr(lang, "sheets_label"))
        self.btn_all.setText(tr(lang, "select_all"))
        self.btn_none.setText(tr(lang, "select_none"))
        self.group_lbl.setText(tr(lang, "layout_group_label"))
        self.chk_per_sheet.setText(tr(lang, "per_sheet_override"))
        self.header_lbl.setText(tr(lang, "header_row_label"))
        self.data_lbl.setText(tr(lang, "data_start_label"))
        self.hint_lbl.setText(tr(lang, "click_row_hint"))
        self.lbl_id.setText(tr(lang, "col_id"))
        self.lbl_price.setText(tr(lang, "col_price"))
        self.lbl_qty.setText(tr(lang, "col_qty"))
        self.lbl_name.setText(tr(lang, "col_name"))
        self.lbl_tags.setText(tr(lang, "col_tags"))

        none_text = tr(lang, "col_none")
        for cmb in (self.cmb_id, self.cmb_price, self.cmb_qty, self.cmb_name):
            if cmb.count() > 0:
                cmb.setItemText(0, none_text)

    def set_workbook(
        self,
        workbook: WorkbookData,
        saved_config: FileSideConfig | None = None,
    ) -> None:
        self._updating = True
        self.workbook = workbook
        self._layouts.clear()
        self.sheet_list.clear()

        saved_selected = set(saved_config.selected_sheets) if saved_config and saved_config.selected_sheets else None
        for sname in workbook.sheet_names:
            rows = workbook.row_count(sname)
            item = QListWidgetItem(f"{sname} ({rows} rows)")
            item.setData(Qt.ItemDataRole.UserRole, sname)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = (sname in saved_selected) if saved_selected is not None else True
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.sheet_list.addItem(item)

            if saved_config and sname in saved_config.layouts:
                self._layouts[sname] = _clone_layout(saved_config.layouts[sname])
            else:
                df = workbook.get_sheet(sname)
                h = detect_header_row(df)
                d = detect_data_start_row(df, h)
                self._layouts[sname] = SheetLayoutConfig(header_row=h, data_start_row=d)

        self._updating = False
        self._on_sheet_selection_changed()

    def selected_sheets(self) -> list[str]:
        out: list[str] = []
        for i in range(self.sheet_list.count()):
            item = self.sheet_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                out.append(str(item.data(Qt.ItemDataRole.UserRole)))
        return out

    def _set_all_sheets(self, checked: bool) -> None:
        self._updating = True
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.sheet_list.count()):
            self.sheet_list.item(i).setCheckState(state)
        self._updating = False
        self._on_sheet_selection_changed()

    def _on_sheet_selection_changed(self) -> None:
        if self._updating or self.workbook is None:
            return
        selected = self.selected_sheets()
        self._groups = group_sheets_by_layout(self.workbook, selected) if selected else []
        self._rebuild_target_combo()

    def _rebuild_target_combo(self) -> None:
        if self.workbook is None:
            return
        self._updating = True
        self.target_combo.clear()
        if self.chk_per_sheet.isChecked():
            for sname in self.selected_sheets():
                self.target_combo.addItem(sname, [sname])
        else:
            for grp in self._groups:
                preview_names = ", ".join(grp.sheets[:3])
                if len(grp.sheets) > 3:
                    preview_names += f", +{len(grp.sheets) - 3}"
                self.target_combo.addItem(f"{grp.group_id}: {preview_names}", list(grp.sheets))
        self._updating = False
        self._on_target_changed()

    def _active_sheets(self) -> list[str]:
        data = self.target_combo.currentData()
        return list(data) if data else []

    def _on_target_changed(self) -> None:
        if self._updating or self.workbook is None:
            return
        sheets = self._active_sheets()
        if not sheets:
            self.preview_model.set_data([], 0, 1)
            return
        rep_sheet = sheets[0]
        cfg = self._layouts.setdefault(rep_sheet, SheetLayoutConfig())

        self._updating = True
        self.spin_header.setValue(cfg.header_row + 1)
        self.spin_data.setValue(cfg.data_start_row + 1)
        rows = self.workbook.preview_rows(rep_sheet, limit=15)
        self.preview_model.set_data(rows, cfg.header_row, cfg.data_start_row)
        self._populate_column_controls(rep_sheet, cfg)
        self._updating = False

    def _populate_column_controls(self, rep_sheet: str, cfg: SheetLayoutConfig) -> None:
        if self.workbook is None:
            return
        df = self.workbook.get_sheet(rep_sheet)
        labels = extract_column_labels(df, cfg.header_row, cfg.data_start_row)
        none_text = tr(self._lang, "col_none")

        for cmb, current_val in (
            (self.cmb_id, cfg.mapping.id_col),
            (self.cmb_price, cfg.mapping.price_col),
            (self.cmb_qty, cfg.mapping.qty_col),
            (self.cmb_name, cfg.mapping.name_col),
        ):
            cmb.clear()
            cmb.addItem(none_text, None)
            for idx, lbl in enumerate(labels):
                cmb.addItem(lbl, idx)
            if current_val is not None and 0 <= current_val < len(labels):
                cmb.setCurrentIndex(current_val + 1)
            else:
                cmb.setCurrentIndex(0)

        self.tag_list.clear()
        selected_tags = set(cfg.mapping.tag_cols)
        for idx, lbl in enumerate(labels):
            item = QListWidgetItem(lbl)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if idx in selected_tags else Qt.CheckState.Unchecked
            )
            self.tag_list.addItem(item)

    def _on_preview_clicked(self, index) -> None:
        if not index.isValid():
            return
        clicked_row = index.row() + 1
        mods = QApplication.keyboardModifiers()
        if mods & Qt.KeyboardModifier.ShiftModifier:
            self.spin_data.setValue(clicked_row)
        else:
            self.spin_header.setValue(clicked_row)
            if self.spin_data.value() <= clicked_row:
                self.spin_data.setValue(clicked_row + 1)

    def _on_row_spin_changed(self) -> None:
        if self._updating or self.workbook is None:
            return
        sheets = self._active_sheets()
        if not sheets:
            return
        h_row = self.spin_header.value() - 1
        d_row = self.spin_data.value() - 1
        for sname in sheets:
            cfg = self._layouts.setdefault(sname, SheetLayoutConfig())
            cfg.header_row = h_row
            cfg.data_start_row = d_row

        self._updating = True
        self.preview_model.set_markers(h_row, d_row)
        self._populate_column_controls(sheets[0], self._layouts[sheets[0]])
        self._updating = False

    def _on_mapping_changed(self) -> None:
        if self._updating:
            return
        sheets = self._active_sheets()
        if not sheets:
            return
        tag_cols = [
            int(self.tag_list.item(i).data(Qt.ItemDataRole.UserRole))
            for i in range(self.tag_list.count())
            if self.tag_list.item(i).checkState() == Qt.CheckState.Checked
        ]
        mapping = ColumnMapping(
            id_col=self.cmb_id.currentData(),
            price_col=self.cmb_price.currentData(),
            qty_col=self.cmb_qty.currentData(),
            name_col=self.cmb_name.currentData(),
            tag_cols=tag_cols,
        )
        for sname in sheets:
            cfg = self._layouts.setdefault(sname, SheetLayoutConfig())
            cfg.mapping = ColumnMapping(
                id_col=mapping.id_col,
                price_col=mapping.price_col,
                qty_col=mapping.qty_col,
                name_col=mapping.name_col,
                tag_cols=list(mapping.tag_cols),
            )

    def build_side_config(self, filters: FilterConfig) -> FileSideConfig:
        selected = self.selected_sheets()
        layouts = {s: _clone_layout(self._layouts[s]) for s in selected if s in self._layouts}
        return FileSideConfig(
            path=self.workbook.path if self.workbook else "",
            selected_sheets=selected,
            layouts=layouts,
            filters=filters,
        )

    def column_label_for(self, col_idx: int) -> str:
        sheets = self.selected_sheets()
        if self.workbook and sheets:
            rep = sheets[0]
            cfg = self._layouts.get(rep, SheetLayoutConfig())
            labels = extract_column_labels(
                self.workbook.get_sheet(rep), cfg.header_row, cfg.data_start_row
            )
            if 0 <= col_idx < len(labels):
                return labels[col_idx]
        return f"Col {col_idx + 1}"


class SideFilterWidget(QGroupBox):
    def __init__(self, side_key: str, lang: str = "en", parent=None) -> None:
        super().__init__(parent)
        self.side_key = side_key
        self._lang = lang
        root = QVBoxLayout(self)

        form = QFormLayout()
        self.lbl_prefixes = QLabel()
        self.edit_prefixes = QLineEdit()
        self.lbl_contains = QLabel()
        self.edit_contains = QLineEdit()
        self.lbl_exclude = QLabel()
        self.edit_exclude = QLineEdit()

        form.addRow(self.lbl_prefixes, self.edit_prefixes)
        form.addRow(self.lbl_contains, self.edit_contains)
        form.addRow(self.lbl_exclude, self.edit_exclude)
        root.addLayout(form)

        self.lbl_tags = QLabel()
        root.addWidget(self.lbl_tags)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        root.addWidget(self.tree, 1)

        self.retranslate(lang)

    def retranslate(self, lang: str) -> None:
        self._lang = lang
        self.setTitle(tr(lang, "side_a_title" if self.side_key == "a" else "side_b_title"))
        self.lbl_prefixes.setText(tr(lang, "id_prefixes_label"))
        self.lbl_contains.setText(tr(lang, "id_contains_label"))
        self.lbl_exclude.setText(tr(lang, "id_exclude_label"))
        self.lbl_tags.setText(tr(lang, "tag_values_label"))

    def apply_filter_config(self, cfg: FilterConfig) -> None:
        self.edit_prefixes.setText(", ".join(cfg.id_prefixes))
        self.edit_contains.setText(cfg.id_contains)
        self.edit_exclude.setText(cfg.id_exclude_contains)

    def populate_tag_values(
        self,
        discovered: dict[int, list[tuple[str, int]]],
        label_lookup,
        saved_filters: FilterConfig | None = None,
    ) -> None:
        self.tree.clear()
        if not discovered:
            placeholder = QTreeWidgetItem([tr(self._lang, "no_tag_cols")])
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.tree.addTopLevelItem(placeholder)
            return

        for col_idx, pairs in discovered.items():
            col_key = str(col_idx)
            includes = set(saved_filters.tag_includes.get(col_key, [])) if saved_filters else set()
            excludes = set(saved_filters.tag_excludes.get(col_key, [])) if saved_filters else set()

            parent_item = QTreeWidgetItem([label_lookup(col_idx)])
            parent_item.setData(0, Qt.ItemDataRole.UserRole, col_idx)
            self.tree.addTopLevelItem(parent_item)

            for val, count in pairs:
                display = val if val else "(blank)"
                child = QTreeWidgetItem([f"{display} ({count})"])
                child.setData(0, Qt.ItemDataRole.UserRole, val)
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                if includes:
                    is_checked = val in includes
                elif excludes:
                    is_checked = val not in excludes
                else:
                    is_checked = True
                child.setCheckState(
                    0, Qt.CheckState.Checked if is_checked else Qt.CheckState.Unchecked
                )
                parent_item.addChild(child)
            parent_item.setExpanded(True)

    def build_filter_config(self) -> FilterConfig:
        prefixes = [p.strip() for p in self.edit_prefixes.text().split(",") if p.strip()]
        tag_includes: dict[str, list[str]] = {}
        tag_excludes: dict[str, list[str]] = {}

        for i in range(self.tree.topLevelItemCount()):
            parent_item = self.tree.topLevelItem(i)
            col_idx = parent_item.data(0, Qt.ItemDataRole.UserRole)
            if col_idx is None:
                continue
            checked_vals: list[str] = []
            unchecked_vals: list[str] = []
            for j in range(parent_item.childCount()):
                child = parent_item.child(j)
                val = str(child.data(0, Qt.ItemDataRole.UserRole))
                if child.checkState(0) == Qt.CheckState.Checked:
                    checked_vals.append(val)
                else:
                    unchecked_vals.append(val)
            if unchecked_vals and checked_vals:
                if len(checked_vals) <= len(unchecked_vals):
                    tag_includes[str(col_idx)] = checked_vals
                else:
                    tag_excludes[str(col_idx)] = unchecked_vals
            elif unchecked_vals and not checked_vals:
                tag_excludes[str(col_idx)] = unchecked_vals

        return FilterConfig(
            tag_includes=tag_includes,
            tag_excludes=tag_excludes,
            id_prefixes=prefixes,
            id_contains=self.edit_contains.text().strip(),
            id_exclude_contains=self.edit_exclude.text().strip(),
        )


class MainWindow(QMainWindow):
    def __init__(self, lang: str = "en") -> None:
        super().__init__()
        self._lang = lang
        self._wb_a: WorkbookData | None = None
        self._wb_b: WorkbookData | None = None
        self._loaded_profile: ComparisonProfile | None = None
        self._last_result: ComparisonResult | None = None
        self._result_mode: str = "anomalies"

        self.resize(1280, 820)
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        self.title_lbl = QLabel()
        self.title_lbl.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.btn_lang = QPushButton()
        self.btn_lang.setFixedWidth(110)
        self.btn_lang.clicked.connect(self._toggle_language)
        top_bar.addWidget(self.title_lbl)
        top_bar.addStretch()
        top_bar.addWidget(self.btn_lang)
        outer.addLayout(top_bar)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)

        self._build_tab_files()
        self._build_tab_layout()
        self._build_tab_filters()
        self._build_tab_results()

        self.statusBar().showMessage(tr(self._lang, "status_ready"))
        self.retranslate()

    def _build_tab_files(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form = QFormLayout()
        self.lbl_file_a = QLabel()
        self.edit_file_a = QLineEdit()
        self.btn_browse_a = QPushButton()
        self.btn_browse_a.clicked.connect(lambda: self._browse_excel(self.edit_file_a))
        row_a = QHBoxLayout()
        row_a.addWidget(self.edit_file_a, 1)
        row_a.addWidget(self.btn_browse_a)
        form.addRow(self.lbl_file_a, row_a)

        self.lbl_file_b = QLabel()
        self.edit_file_b = QLineEdit()
        self.btn_browse_b = QPushButton()
        self.btn_browse_b.clicked.connect(lambda: self._browse_excel(self.edit_file_b))
        row_b = QHBoxLayout()
        row_b.addWidget(self.edit_file_b, 1)
        row_b.addWidget(self.btn_browse_b)
        form.addRow(self.lbl_file_b, row_b)
        layout.addLayout(form)

        self.btn_load = QPushButton()
        self.btn_load.setMinimumHeight(36)
        self.btn_load.clicked.connect(self._load_workbooks)
        layout.addWidget(self.btn_load)

        self.lbl_status_a = QLabel()
        self.lbl_status_b = QLabel()
        layout.addWidget(self.lbl_status_a)
        layout.addWidget(self.lbl_status_b)

        self.profile_group = QGroupBox()
        prof_row = QHBoxLayout(self.profile_group)
        self.btn_load_profile = QPushButton()
        self.btn_save_profile = QPushButton()
        self.btn_load_profile.clicked.connect(self._on_load_profile)
        self.btn_save_profile.clicked.connect(self._on_save_profile)
        prof_row.addWidget(self.btn_load_profile)
        prof_row.addWidget(self.btn_save_profile)
        prof_row.addStretch()
        layout.addWidget(self.profile_group)

        layout.addStretch()
        self.tabs.addTab(tab, "")

    def _build_tab_layout(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.side_layout_a = SideLayoutWidget("a", self._lang)
        self.side_layout_b = SideLayoutWidget("b", self._lang)
        splitter.addWidget(self.side_layout_a)
        splitter.addWidget(self.side_layout_b)
        layout.addWidget(splitter, 1)
        self.tabs.addTab(tab, "")

    def _build_tab_filters(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_row = QHBoxLayout()
        self.btn_scan_tags = QPushButton()
        self.btn_scan_tags.clicked.connect(self._scan_tag_values)
        top_row.addWidget(self.btn_scan_tags)
        top_row.addStretch()
        layout.addLayout(top_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.side_filter_a = SideFilterWidget("a", self._lang)
        self.side_filter_b = SideFilterWidget("b", self._lang)
        splitter.addWidget(self.side_filter_a)
        splitter.addWidget(self.side_filter_b)
        layout.addWidget(splitter, 1)

        fuzzy_row = QHBoxLayout()
        self.chk_fuzzy = QCheckBox()
        self.lbl_fuzzy_thr = QLabel()
        self.spin_fuzzy = QSpinBox()
        self.spin_fuzzy.setRange(50, 100)
        self.spin_fuzzy.setValue(80)
        fuzzy_row.addWidget(self.chk_fuzzy)
        fuzzy_row.addStretch()
        fuzzy_row.addWidget(self.lbl_fuzzy_thr)
        fuzzy_row.addWidget(self.spin_fuzzy)
        layout.addLayout(fuzzy_row)

        self.tabs.addTab(tab, "")

    def _build_tab_results(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        action_row = QHBoxLayout()
        self.btn_run = QPushButton()
        self.btn_run.setMinimumHeight(34)
        self.run_menu = QMenu(self.btn_run)
        self.act_find_anomalies = self.run_menu.addAction("")
        self.act_find_similarities = self.run_menu.addAction("")
        self.act_find_anomalies.triggered.connect(lambda: self._run_comparison("anomalies"))
        self.act_find_similarities.triggered.connect(lambda: self._run_comparison("similarities"))
        self.btn_run.setMenu(self.run_menu)
        self.btn_export = QPushButton()
        self.btn_export.setMinimumHeight(34)
        self.btn_export.clicked.connect(self._export_csv)
        self.btn_export_xls = QPushButton()
        self.btn_export_xls.setMinimumHeight(34)
        self.btn_export_xls.clicked.connect(self._export_xls)
        action_row.addWidget(self.btn_run)
        action_row.addWidget(self.btn_export)
        action_row.addWidget(self.btn_export_xls)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.summary_lbl = QLabel()
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setStyleSheet("font-weight: bold; padding: 4px 0;")
        layout.addWidget(self.summary_lbl)

        filter_row = QHBoxLayout()
        self.lbl_filter_type = QLabel()
        self.cmb_filter_type = QComboBox()
        self.cmb_filter_type.currentIndexChanged.connect(self._apply_result_filter)
        self.btn_autofit_all = QPushButton()
        self.btn_autofit_all.clicked.connect(self._autofit_all_columns)
        self.lbl_filter_search = QLabel()
        self.edit_filter_search = QLineEdit()
        self.edit_filter_search.setMaximumWidth(240)
        self.edit_filter_search.textChanged.connect(self._apply_result_filter)
        self.btn_clear_filters = QPushButton()
        self.btn_clear_filters.clicked.connect(self._clear_result_filters)
        self.lbl_showing = QLabel()
        filter_row.addWidget(self.lbl_filter_type)
        filter_row.addWidget(self.cmb_filter_type)
        filter_row.addWidget(self.btn_autofit_all)
        filter_row.addWidget(self.lbl_filter_search)
        filter_row.addWidget(self.edit_filter_search)
        filter_row.addStretch()
        filter_row.addWidget(self.btn_clear_filters)
        filter_row.addWidget(self.lbl_showing)
        layout.addLayout(filter_row)

        self.result_model = AnomalyTableModel(self._lang, self)
        self.result_table = QTableView()
        self.result_table.setModel(self.result_model)
        self.result_header = FilterHeaderView(self.result_table)
        self.result_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.result_header.sort_clicked.connect(self._on_header_sort_clicked)
        self.result_header.filter_clicked.connect(self._on_header_filter_clicked)
        self.result_table.setHorizontalHeader(self.result_header)
        self.result_table.setAlternatingRowColors(False)
        layout.addWidget(self.result_table, 1)

        self.tabs.addTab(tab, "")

    def _toggle_language(self) -> None:
        self._lang = "ro" if self._lang == "en" else "en"
        self.retranslate()

    def retranslate(self) -> None:
        lang = self._lang
        self.setWindowTitle(tr(lang, "app_title"))
        self.title_lbl.setText(tr(lang, "app_title"))
        self.btn_lang.setText(tr(lang, "lang_button"))

        self.tabs.setTabText(0, tr(lang, "tab_files"))
        self.tabs.setTabText(1, tr(lang, "tab_layout"))
        self.tabs.setTabText(2, tr(lang, "tab_filters"))
        self.tabs.setTabText(3, tr(lang, "tab_results"))

        self.lbl_file_a.setText(tr(lang, "file_a_label"))
        self.lbl_file_b.setText(tr(lang, "file_b_label"))
        self.btn_browse_a.setText(tr(lang, "browse"))
        self.btn_browse_b.setText(tr(lang, "browse"))
        self.btn_load.setText(tr(lang, "load_files"))
        self.profile_group.setTitle(tr(lang, "profile_group"))
        self.btn_load_profile.setText(tr(lang, "load_profile"))
        self.btn_save_profile.setText(tr(lang, "save_profile"))
        self._refresh_loaded_labels()

        self.side_layout_a.retranslate(lang)
        self.side_layout_b.retranslate(lang)
        self.side_filter_a.retranslate(lang)
        self.side_filter_b.retranslate(lang)

        self.btn_scan_tags.setText(tr(lang, "refresh_filters"))
        self.chk_fuzzy.setText(tr(lang, "fuzzy_toggle"))
        self.lbl_fuzzy_thr.setText(tr(lang, "fuzzy_threshold"))

        self.btn_run.setText(tr(lang, "run_menu"))
        self.act_find_anomalies.setText(tr(lang, "run_anomalies"))
        self.act_find_similarities.setText(tr(lang, "run_similarities"))
        self.btn_export.setText(tr(lang, "export_csv"))
        self.btn_export_xls.setText(tr(lang, "export_xls"))
        self.lbl_filter_type.setText(tr(lang, "filter_anomaly_type"))
        self.btn_autofit_all.setText(tr(lang, "autofit_all"))
        self.lbl_filter_search.setText(tr(lang, "filter_search"))
        self.btn_clear_filters.setText(tr(lang, "clear_filters"))

        self._rebuild_type_filter_combo()

        self.result_model.set_language(lang)
        self._refresh_summary_label()

    def _rebuild_type_filter_combo(self) -> None:
        lang = self._lang
        current_code = self.cmb_filter_type.currentData() or ""
        self.cmb_filter_type.blockSignals(True)
        self.cmb_filter_type.clear()
        self.cmb_filter_type.addItem(tr(lang, "filter_all"), "")
        if self._result_mode == "similarities":
            codes = ("EXACT_MATCH",)
        else:
            codes = tuple(c for c in ANOMALY_LABELS["en"] if c != "EXACT_MATCH")
        for code in codes:
            self.cmb_filter_type.addItem(anomaly_label(lang, code), code)
        idx = self.cmb_filter_type.findData(current_code)
        self.cmb_filter_type.setCurrentIndex(max(idx, 0))
        self.cmb_filter_type.blockSignals(False)

    def _refresh_loaded_labels(self) -> None:
        lang = self._lang
        if self._wb_a:
            self.lbl_status_a.setText(
                f"{tr(lang, 'side_a_title')}: "
                + tr(lang, "loaded_info", name=self._wb_a.filename, sheets=len(self._wb_a.sheet_names))
            )
        else:
            self.lbl_status_a.setText(f"{tr(lang, 'side_a_title')}: {tr(lang, 'not_loaded')}")

        if self._wb_b:
            self.lbl_status_b.setText(
                f"{tr(lang, 'side_b_title')}: "
                + tr(lang, "loaded_info", name=self._wb_b.filename, sheets=len(self._wb_b.sheet_names))
            )
        else:
            self.lbl_status_b.setText(f"{tr(lang, 'side_b_title')}: {tr(lang, 'not_loaded')}")

    def _browse_excel(self, target_edit: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr(self._lang, "browse"), "", tr(self._lang, "excel_dialog_filter")
        )
        if path:
            target_edit.setText(path)

    def _load_workbooks(self, profile: ComparisonProfile | None = None) -> None:
        path_a = self.edit_file_a.text().strip()
        path_b = self.edit_file_b.text().strip()
        if not path_a or not path_b:
            QMessageBox.warning(self, tr(self._lang, "err_title"), tr(self._lang, "err_load_both"))
            return

        self.statusBar().showMessage(tr(self._lang, "status_loading"))
        QApplication.processEvents()
        try:
            self._wb_a = load_workbook(path_a)
            self._wb_b = load_workbook(path_b)
        except Exception as exc:
            QMessageBox.critical(self, tr(self._lang, "err_title"), str(exc))
            self.statusBar().showMessage(tr(self._lang, "status_ready"))
            return

        self.side_layout_a.set_workbook(self._wb_a, profile.side_a if profile else None)
        self.side_layout_b.set_workbook(self._wb_b, profile.side_b if profile else None)
        if profile:
            self.side_filter_a.apply_filter_config(profile.side_a.filters)
            self.side_filter_b.apply_filter_config(profile.side_b.filters)
            self.chk_fuzzy.setChecked(profile.fuzzy_hints)
            self.spin_fuzzy.setValue(profile.fuzzy_threshold)

        self._refresh_loaded_labels()
        self._scan_tag_values(saved_profile=profile)
        self.statusBar().showMessage(tr(self._lang, "status_ready"))

    def _scan_tag_values(self, saved_profile: ComparisonProfile | None = None) -> None:
        if not self._wb_a or not self._wb_b:
            return
        cfg_a = self.side_layout_a.build_side_config(self.side_filter_a.build_filter_config())
        cfg_b = self.side_layout_b.build_side_config(self.side_filter_b.build_filter_config())
        tags_a = discover_tag_values(self._wb_a, cfg_a)
        tags_b = discover_tag_values(self._wb_b, cfg_b)
        self.side_filter_a.populate_tag_values(
            tags_a,
            self.side_layout_a.column_label_for,
            saved_profile.side_a.filters if saved_profile else None,
        )
        self.side_filter_b.populate_tag_values(
            tags_b,
            self.side_layout_b.column_label_for,
            saved_profile.side_b.filters if saved_profile else None,
        )

    def _build_current_profile(self, name: str = "Custom") -> ComparisonProfile:
        cfg_a = self.side_layout_a.build_side_config(self.side_filter_a.build_filter_config())
        cfg_b = self.side_layout_b.build_side_config(self.side_filter_b.build_filter_config())
        return ComparisonProfile(
            name=name,
            language=self._lang,
            fuzzy_hints=self.chk_fuzzy.isChecked(),
            fuzzy_threshold=self.spin_fuzzy.value(),
            side_a=cfg_a,
            side_b=cfg_b,
        )

    def _on_load_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr(self._lang, "load_profile"), "profiles", tr(self._lang, "profile_dialog_filter")
        )
        if not path:
            return
        try:
            profile = load_profile(path)
        except Exception as exc:
            QMessageBox.critical(self, tr(self._lang, "err_title"), str(exc))
            return

        self._loaded_profile = profile
        if profile.language in ("en", "ro") and profile.language != self._lang:
            self._lang = profile.language
            self.retranslate()

        base_dir = Path(path).resolve().parent.parent
        for edit, raw_path in ((self.edit_file_a, profile.side_a.path), (self.edit_file_b, profile.side_b.path)):
            if not raw_path:
                continue
            p = Path(raw_path)
            if not p.is_absolute() and (base_dir / p).exists():
                p = (base_dir / p).resolve()
            edit.setText(str(p))

        if Path(self.edit_file_a.text()).exists() and Path(self.edit_file_b.text()).exists():
            self._load_workbooks(profile=profile)
        self.statusBar().showMessage(tr(self._lang, "profile_loaded", name=profile.name))

    def _on_save_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr(self._lang, "save_profile"), "profiles/profile.yaml", tr(self._lang, "profile_dialog_filter")
        )
        if not path:
            return
        try:
            profile = self._build_current_profile(name=Path(path).stem)
            save_profile(profile, path)
            QMessageBox.information(
                self, tr(self._lang, "info_title"), tr(self._lang, "profile_saved", path=path)
            )
        except Exception as exc:
            QMessageBox.critical(self, tr(self._lang, "err_title"), str(exc))

    def _run_comparison(self, mode: str = "anomalies") -> None:
        if not self._wb_a or not self._wb_b:
            QMessageBox.warning(self, tr(self._lang, "err_title"), tr(self._lang, "err_load_both"))
            return

        profile = self._build_current_profile()
        if not profile.side_a.selected_sheets or not profile.side_b.selected_sheets:
            QMessageBox.warning(self, tr(self._lang, "err_title"), tr(self._lang, "err_no_sheets"))
            return

        for side_cfg, side_key in ((profile.side_a, "side_a_title"), (profile.side_b, "side_b_title")):
            missing_id = any(
                side_cfg.layouts.get(s) is None or side_cfg.layouts[s].mapping.id_col is None
                for s in side_cfg.selected_sheets
            )
            if missing_id:
                QMessageBox.warning(
                    self,
                    tr(self._lang, "err_title"),
                    tr(self._lang, "err_no_id_col", side=tr(self._lang, side_key)),
                )
                return

        self.statusBar().showMessage(tr(self._lang, "status_comparing"))
        QApplication.processEvents()

        t0 = time.perf_counter()
        ext_a = extract_side_items(self._wb_a, profile.side_a)
        ext_b = extract_side_items(self._wb_b, profile.side_b)
        result = compare_sides(
            ext_a,
            ext_b,
            fuzzy_hints=profile.fuzzy_hints if mode == "anomalies" else False,
            fuzzy_threshold=profile.fuzzy_threshold,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        self._last_result = result
        self._result_mode = mode
        self._rebuild_type_filter_combo()
        rows_to_show = result.matches if mode == "similarities" else result.anomalies
        self.result_model.set_rows(rows_to_show)
        self._sync_result_header()
        self._refresh_summary_label()
        status_key = "status_done_similarities" if mode == "similarities" else "status_done"
        self.statusBar().showMessage(
            tr(self._lang, status_key, ms=elapsed_ms, count=len(rows_to_show))
        )

    def _sync_result_header(self) -> None:
        self.result_header.set_state(
            self.result_model.active_filter_columns(), self.result_model.sort_specs
        )
        self.lbl_showing.setText(
            tr(
                self._lang,
                "showing_rows",
                shown=self.result_model.shown_count(),
                total=self.result_model.total_count(),
            )
        )

    def _on_header_sort_clicked(self, col: int) -> None:
        self.result_model.cycle_sort(col)
        self._sync_result_header()

    def _autofit_column(self, col: int) -> None:
        if col < 0 or col >= self.result_model.columnCount() or self.result_header.isSectionHidden(col):
            return
        fm_header = self.result_header.fontMetrics()
        fm_cell = self.result_table.fontMetrics()
        header_text = str(
            self.result_model.headerData(col, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole) or ""
        )
        # Reserve space for the blue sort arrow so autofitted headers never clip.
        best_w = fm_header.horizontalAdvance(header_text) + 42

        sample_rows = self.result_model.visible_rows()[:500]
        for row in sample_rows:
            val = anomaly_label(self._lang, row.anomaly_type) if col == 0 else row.as_tuple()[col]
            if val:
                best_w = max(best_w, fm_cell.horizontalAdvance(val) + 20)
        self.result_header.resizeSection(col, max(60, min(best_w, 420)))

    def _autofit_all_columns(self) -> None:
        for col in self.result_header.visible_columns():
            self._autofit_column(col)

    def _on_header_filter_clicked(self, col: int, global_pos) -> None:
        if self._last_result is None:
            return
        values = self.result_model.unique_values_for_column(col)
        popup = ColumnFilterPopup(
            col=col,
            values=values,
            current_allowed=self.result_model.get_column_filter(col),
            lang=self._lang,
            has_hidden_cols=bool(self.result_header.hidden_columns()),
            parent=self,
        )
        popup.move(global_pos)
        if popup.exec() == ColumnFilterPopup.DialogCode.Accepted:
            if popup.requested_autofit:
                self._autofit_column(col)
            elif popup.requested_show_all:
                self.result_header.show_all_columns()
            elif popup.chosen_sort is not None:
                self.result_model.set_sort(col, popup.chosen_sort)
            elif popup.applied_filter:
                self.result_model.set_column_filter(col, popup.chosen_allowed)
            self._sync_result_header()

    def _clear_result_filters(self) -> None:
        self.cmb_filter_type.blockSignals(True)
        self.edit_filter_search.blockSignals(True)
        self.cmb_filter_type.setCurrentIndex(0)
        self.edit_filter_search.clear()
        self.cmb_filter_type.blockSignals(False)
        self.edit_filter_search.blockSignals(False)
        self.result_model.clear_all_filters()
        self._sync_result_header()

    def _refresh_summary_label(self) -> None:
        self._sync_result_header()
        if self._last_result is None:
            self.summary_lbl.setText("")
            return
        s = self._last_result.summary
        self.summary_lbl.setText(
            tr(
                self._lang,
                "summary_template",
                matched=s.matched,
                anomalies=s.total_anomalies,
                miss_b=s.missing_in_b,
                miss_a=s.missing_in_a,
                price=s.price_mismatch,
                qty=s.qty_mismatch,
                both=s.price_and_qty_mismatch,
                dup_a=s.duplicate_in_a,
                dup_b=s.duplicate_in_b,
                blank_a=s.blank_skipped_a,
                blank_b=s.blank_skipped_b,
            )
        )

    def _apply_result_filter(self) -> None:
        atype = self.cmb_filter_type.currentData() or ""
        self.result_model.set_filter(atype, self.edit_filter_search.text())
        self._sync_result_header()

    def _export_csv(self) -> None:
        if self._last_result is None:
            QMessageBox.warning(self, tr(self._lang, "err_title"), tr(self._lang, "err_no_results"))
            return
        exports_dir = Path("exports").resolve()
        exports_dir.mkdir(parents=True, exist_ok=True)
        stem = "similarities" if self._result_mode == "similarities" else "anomalies"
        default_path = str(exports_dir / f"{stem}.csv")
        path, _ = QFileDialog.getSaveFileName(
            self, tr(self._lang, "export_csv"), default_path, tr(self._lang, "csv_dialog_filter")
        )
        if not path:
            return
        try:
            export_anomalies_csv(
                self.result_model.visible_rows(),
                path,
                lang=self._lang,
                visible_columns=self.result_header.visible_columns(),
            )
            QMessageBox.information(
                self, tr(self._lang, "info_title"), tr(self._lang, "export_success", path=path)
            )
        except Exception as exc:
            QMessageBox.critical(self, tr(self._lang, "err_title"), str(exc))

    def _export_xls(self) -> None:
        if self._last_result is None:
            QMessageBox.warning(self, tr(self._lang, "err_title"), tr(self._lang, "err_no_results"))
            return
        exports_dir = Path("exports").resolve()
        exports_dir.mkdir(parents=True, exist_ok=True)
        stem = "similarities" if self._result_mode == "similarities" else "anomalies"
        default_path = str(exports_dir / f"{stem}.xls")
        path, _ = QFileDialog.getSaveFileName(
            self, tr(self._lang, "export_xls"), default_path, tr(self._lang, "xls_dialog_filter")
        )
        if not path:
            return
        sheet_base = (
            ("Similitudini" if self._lang == "ro" else "Similarities")
            if self._result_mode == "similarities"
            else ("Anomalii" if self._lang == "ro" else "Anomalies")
        )
        try:
            export_anomalies_xls(
                self.result_model.visible_rows(),
                path,
                lang=self._lang,
                visible_columns=self.result_header.visible_columns(),
                sheet_base_name=sheet_base,
            )
            QMessageBox.information(
                self, tr(self._lang, "info_title"), tr(self._lang, "export_xls_success", path=path)
            )
        except Exception as exc:
            QMessageBox.critical(self, tr(self._lang, "err_title"), str(exc))
