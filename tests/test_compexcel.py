from __future__ import annotations

import csv
from decimal import Decimal
import os
from pathlib import Path

import pytest

from compexcel.compare import (
    ItemRecord,
    SideExtraction,
    compare_sides,
    extract_side_items,
    normalize_id,
    parse_decimal,
)
from compexcel.export import export_anomalies_csv, export_anomalies_xls
from compexcel.i18n import anomaly_label, csv_headers
from compexcel.loader import load_workbook
from compexcel.profile import (
    ColumnMapping,
    ComparisonProfile,
    FileSideConfig,
    FilterConfig,
    SheetLayoutConfig,
    load_profile,
    save_profile,
)


def test_normalize_id() -> None:
    assert normalize_id("MF 970") == "MF970"
    assert normalize_id("  mf\u00a0970  ") == "MF970"
    assert normalize_id("OB  3350") == "OB3350"
    assert normalize_id("") == ""
    assert normalize_id(None) == ""


def test_parse_decimal_variants() -> None:
    assert parse_decimal("549.99") == Decimal("549.99")
    assert parse_decimal("549,99") == Decimal("549.99")
    assert parse_decimal("1.234,56 RON") == Decimal("1234.56")
    assert parse_decimal("1,234.56 €") == Decimal("1234.56")
    assert parse_decimal("-0.00") == Decimal("0")
    assert parse_decimal("") is None
    assert parse_decimal("#NAME?") is None


def test_compare_sides_anomalies_and_duplicates() -> None:
    ext_a = SideExtraction(
        items=[
            ItemRecord("MF1", "MF 1", "Laptop Pro", Decimal("1000"), Decimal("1"), "S1", 2),
            ItemRecord("MF2", "MF 2", "Monitor 24", Decimal("549.99"), Decimal("1"), "S1", 3),
            ItemRecord("MF3", "MF 3", "Chair", Decimal("200"), Decimal("2"), "S1", 4),
            ItemRecord("MF4", "MF 4", "Desk", Decimal("500"), Decimal("1"), "S1", 5),
            ItemRecord("MF5", "MF 5", "Printer", Decimal("800"), Decimal("1"), "S1", 6),
            ItemRecord("DUP1", "DUP 1", "Phone A", Decimal("300"), Decimal("1"), "S1", 7),
            ItemRecord("DUP1", "DUP1", "Phone B", Decimal("350"), Decimal("1"), "S1", 8),
        ],
        blank_id_skipped=2,
        filtered_out=0,
        has_price_col=True,
        has_qty_col=True,
    )
    ext_b = SideExtraction(
        items=[
            ItemRecord("MF1", "MF1", "Laptop Pro", Decimal("1000.00"), Decimal("1"), "Sheet", 2),
            ItemRecord("MF2", "MF2", "Monitor 24", Decimal("550"), Decimal("1"), "Sheet", 3),
            ItemRecord("MF3", "MF3", "Chair", Decimal("200"), Decimal("3"), "Sheet", 4),
            ItemRecord("MF4", "MF4", "Desk", Decimal("510"), Decimal("2"), "Sheet", 5),
            ItemRecord("MF6", "MF6", "Printer Laser", Decimal("800"), Decimal("1"), "Sheet", 6),
            ItemRecord("DUP1", "DUP1", "Phone A", Decimal("300"), Decimal("1"), "Sheet", 7),
        ],
        blank_id_skipped=1,
        filtered_out=0,
        has_price_col=True,
        has_qty_col=True,
    )

    res = compare_sides(ext_a, ext_b, fuzzy_hints=True, fuzzy_threshold=60)
    s = res.summary
    assert s.matched == 1
    assert len(res.matches) == 1
    assert res.matches[0].anomaly_type == "EXACT_MATCH"
    assert res.matches[0].item_id_norm == "MF1"
    assert res.matches[0].price_diff == "0"
    assert s.price_mismatch == 1
    assert s.qty_mismatch == 1
    assert s.price_and_qty_mismatch == 1
    assert s.missing_in_b == 1
    assert s.missing_in_a == 1
    assert s.duplicate_in_a == 2
    assert s.duplicate_in_b == 0
    assert s.blank_skipped_a == 2
    assert s.blank_skipped_b == 1

    by_id = {(a.anomaly_type, a.item_id_norm): a for a in res.anomalies}
    assert by_id[("PRICE_MISMATCH", "MF2")].price_diff == "0.01"
    assert by_id[("QTY_MISMATCH", "MF3")].qty_diff == "1"
    assert by_id[("PRICE_AND_QTY_MISMATCH", "MF4")].price_diff == "10"
    assert "MF6" in by_id[("MISSING_IN_B", "MF5")].fuzzy_hint


def test_export_csv_en_and_ro(tmp_path: Path) -> None:
    ext_a = SideExtraction(
        items=[ItemRecord("OB1", "OB 1", "Monitor", Decimal("100"), Decimal("1"), "Ob inv", 7)],
        blank_id_skipped=0,
        filtered_out=0,
        has_price_col=True,
        has_qty_col=True,
    )
    ext_b = SideExtraction(
        items=[ItemRecord("OB1", "OB1", "Monitor", Decimal("120"), Decimal("1"), "Sheet", 3)],
        blank_id_skipped=0,
        filtered_out=0,
        has_price_col=True,
        has_qty_col=True,
    )
    res = compare_sides(ext_a, ext_b)

    for lang in ("en", "ro"):
        out = export_anomalies_csv(res, tmp_path / f"report_{lang}.csv", lang=lang)
        raw_bytes = out.read_bytes()
        assert raw_bytes.startswith(b"\xef\xbb\xbf")
        with out.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        assert rows[0] == csv_headers(lang)
        assert rows[1][0] == anomaly_label(lang, "PRICE_MISMATCH")
        assert rows[1][8] == "20"


def test_profile_yaml_and_json_roundtrip(tmp_path: Path) -> None:
    profile = ComparisonProfile(
        name="Roundtrip",
        language="ro",
        fuzzy_hints=True,
        fuzzy_threshold=85,
        side_a=FileSideConfig(
            path="a.xls",
            selected_sheets=["Cont 208"],
            layouts={"Cont 208": SheetLayoutConfig(2, 5, ColumnMapping(2, 9, 5, 1, [19]))},
            filters=FilterConfig(tag_includes={"19": ["DFCB"]}, id_prefixes=["SF"]),
        ),
        side_b=FileSideConfig(
            path="b.xls",
            selected_sheets=["Sheet"],
            layouts={"Sheet": SheetLayoutConfig(1, 2, ColumnMapping(3, 12, 16, 2, [30]))},
        ),
    )

    for ext in (".yaml", ".json"):
        p = tmp_path / f"test{ext}"
        save_profile(profile, p)
        loaded = load_profile(p)
        assert loaded == profile


def test_real_sample_xls_end_to_end() -> None:
    profile_path = Path("profiles/inventory_sample.yaml")
    if not profile_path.exists():
        pytest.skip("Sample profile not found")
    profile = load_profile(profile_path)
    if not Path(profile.side_a.path).exists() or not Path(profile.side_b.path).exists():
        pytest.skip("Sample .xls files not present in input/")

    wb_a = load_workbook(profile.side_a.path)
    wb_b = load_workbook(profile.side_b.path)
    ext_a = extract_side_items(wb_a, profile.side_a)
    ext_b = extract_side_items(wb_b, profile.side_b)
    res = compare_sides(ext_a, ext_b)

    assert len(ext_a.items) > 1000
    assert len(ext_b.items) > 1000
    assert res.summary.matched > 0
    assert res.summary.total_anomalies >= 0


def test_gui_headless_smoke_and_language_toggle() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from compexcel.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    win = MainWindow(lang="en")
    assert win.btn_lang.text() == "Română"
    assert "Files" in win.tabs.tabText(0)
    assert win.btn_run.text() == "Run"
    assert win.act_find_anomalies.text() == "Find Anomalies"
    assert win.act_find_similarities.text() == "Find Similarities"

    win._toggle_language()
    assert win.btn_lang.text() == "English"
    assert "Fișiere" in win.tabs.tabText(0)
    assert "Resetează" in win.btn_clear_filters.text()
    assert win.btn_run.text() == "Rulează"
    assert win.act_find_similarities.text() == "Găsește Similitudini"
    win.close()


def test_anomaly_model_sorting_column_filters_and_filtered_export(tmp_path: Path) -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from compexcel.compare import AnomalyRow
    from compexcel.ui.filter_header import ColumnFilterPopup
    from compexcel.ui.preview_model import AnomalyTableModel

    _ = QApplication.instance() or QApplication([])
    rows = [
        AnomalyRow("PRICE_MISMATCH", "A1", name_a="Zebra", price_a="100", price_b="80", price_diff="-20", sheet_a="Cont 208"),
        AnomalyRow("PRICE_MISMATCH", "A2", name_a="Apple", price_a="20", price_b="520", price_diff="500", sheet_a="Cont 208"),
        AnomalyRow("PRICE_MISMATCH", "A3", name_a="Mango", price_a="1000", price_b="200", price_diff="-800", sheet_a="Ob inv"),
        AnomalyRow("MISSING_IN_A", "B1", name_b="Only B", price_b="50", sheet_b="Sheet"),
    ]

    model = AnomalyTableModel(lang="en")
    model.set_rows(rows)

    # Numeric sort on Price A (col 6): 20 < 100 < 1000, blank ("") always last
    model.cycle_sort(6)
    assert [r.item_id_norm for r in model.visible_rows()] == ["A2", "A1", "A3", "B1"]
    model.cycle_sort(6)
    assert [r.item_id_norm for r in model.visible_rows()] == ["A3", "A1", "A2", "B1"]

    # Signed vs absolute magnitude sort on Price Diff (col 8)
    model.set_sort(6, "")
    model.set_sort(8, "desc")
    assert [r.item_id_norm for r in model.visible_rows()] == ["A2", "A1", "A3", "B1"]
    model.set_sort(8, "abs_desc")
    assert [r.item_id_norm for r in model.visible_rows()] == ["A3", "A2", "A1", "B1"]

    # Multi-column sort: left-to-right priority (col 12 Sheet A asc, then col 6 Price A desc)
    model.clear_all_filters()
    model.set_sort(12, "asc")
    model.set_sort(6, "desc")
    # col 6 (Price A) is left of col 12 (Sheet A), so Price A desc takes priority
    assert [r.item_id_norm for r in model.visible_rows()] == ["A3", "A1", "A2", "B1"]

    # Equal Anomaly Type (col 0 asc) broken by Price A (col 6 asc)
    model.clear_all_filters()
    model.set_sort(0, "asc")
    model.set_sort(6, "asc")
    assert [r.item_id_norm for r in model.visible_rows()] == ["B1", "A2", "A1", "A3"]

    # Per-column checklist filter on Sheet A (col 12)
    model.clear_all_filters()
    model.set_sort(8, "abs_desc")
    unique_sheets = [raw for raw, _, _ in model.unique_values_for_column(12)]
    assert "" in unique_sheets and "Cont 208" in unique_sheets and "Ob inv" in unique_sheets
    model.set_column_filter(12, {"Cont 208"})
    assert [r.item_id_norm for r in model.visible_rows()] == ["A2", "A1"]

    # CSV export reflects currently filtered & sorted rows and omits hidden columns
    out = export_anomalies_csv(
        model.visible_rows(),
        tmp_path / "filtered.csv",
        lang="en",
        visible_columns=[0, 1, 6, 8],
    )
    with out.open("r", encoding="utf-8-sig", newline="") as handle:
        exported = list(csv.reader(handle))
    assert len(exported) == 3
    assert len(exported[0]) == 4
    assert [exported[1][1], exported[2][1]] == ["A2", "A1"]

    # Popup constructs cleanly without parenthetical sort labels
    popup = ColumnFilterPopup(8, model.unique_values_for_column(8), None, "ro", has_hidden_cols=True)
    popup.close()

    model.clear_all_filters()
    assert model.shown_count() == 4
    assert model.sort_specs == {}


def test_header_hide_unhide_and_autofit() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from compexcel.compare import AnomalyRow
    from compexcel.ui.main_window import MainWindow

    _ = QApplication.instance() or QApplication([])
    win = MainWindow(lang="en")
    win.result_model.set_rows([
        AnomalyRow("PRICE_MISMATCH", "OB1", name_a="Very Long Product Name Example", price_a="100", price_b="250", price_diff="150")
    ])
    header = win.result_header

    assert header.hidden_columns() == []
    header.hide_column(2)
    header.hide_column(3)
    assert header.hidden_columns() == [2, 3]
    markers = header._hidden_gap_markers()
    assert len(markers) == 1
    assert markers[0][1] == [2, 3]

    header.unhide_columns(markers[0][1])
    assert header.hidden_columns() == []

    win._autofit_all_columns()
    assert header.sectionSize(4) >= 60
    win.close()


def test_export_xls_roundtrip(tmp_path: Path) -> None:
    from compexcel.compare import AnomalyRow

    rows = [
        AnomalyRow("PRICE_MISMATCH", "OB1", item_id_a="OB 1", name_a="Monitor", price_a="549.99", price_b="550", price_diff="0.01"),
        AnomalyRow("MISSING_IN_B", "MF2", item_id_a="MF 2", name_a="Birou", price_a="1200"),
    ]
    out = export_anomalies_xls(rows, tmp_path / "report.xls", lang="ro", visible_columns=[0, 1, 6, 8])
    assert out.exists()

    wb = load_workbook(out)
    assert wb.sheet_names == ["Anomalii"]
    df = wb.get_sheet("Anomalii")
    assert df.shape == (3, 4)
    assert list(df.row(0)) == [csv_headers("ro")[c] for c in (0, 1, 6, 8)]
    assert df.row(1)[0] == anomaly_label("ro", "PRICE_MISMATCH")
    assert df.row(1)[1] == "OB1"
    assert float(df.row(1)[2]) == pytest.approx(549.99)
    assert float(df.row(1)[3]) == pytest.approx(0.01)
