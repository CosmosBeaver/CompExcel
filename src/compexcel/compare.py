from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import re

from compexcel.loader import WorkbookData
from compexcel.profile import FileSideConfig, FilterConfig

try:
    from rapidfuzz import fuzz, process as rf_process
except ImportError:
    fuzz = None
    rf_process = None


_SPACE_RE = re.compile(r"[\s\u00a0]+")
_CURRENCY_RE = re.compile(r"(?i)\b(ron|lei|eur|usd|gbp)\b|[€$£]")


def normalize_id(raw: str | None) -> str:
    if raw is None:
        return ""
    cleaned = _SPACE_RE.sub("", str(raw).strip()).upper()
    return cleaned


def parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    text = _CURRENCY_RE.sub("", str(raw)).strip()
    text = _SPACE_RE.sub("", text)
    if not text:
        return None

    # Disambiguate European (1.234,56) vs US (1,234.56) thousand/decimal separators.
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        if text.count(",") == 1:
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")

    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return Decimal("0") if value == 0 else value


def format_decimal(value: Decimal | None) -> str:
    if value is None:
        return ""
    normalized = value.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


@dataclass
class ItemRecord:
    item_id_norm: str
    item_id_raw: str
    name: str
    price: Decimal | None
    qty: Decimal | None
    sheet: str
    excel_row: int
    tags: dict[int, str] = field(default_factory=dict)

    def tag_summary(self) -> str:
        return " | ".join(v for v in self.tags.values() if v)


@dataclass
class SideExtraction:
    items: list[ItemRecord]
    blank_id_skipped: int
    filtered_out: int
    has_price_col: bool
    has_qty_col: bool


@dataclass
class AnomalyRow:
    anomaly_type: str
    item_id_norm: str
    item_id_a: str = ""
    item_id_b: str = ""
    name_a: str = ""
    name_b: str = ""
    price_a: str = ""
    price_b: str = ""
    price_diff: str = ""
    qty_a: str = ""
    qty_b: str = ""
    qty_diff: str = ""
    sheet_a: str = ""
    row_a: str = ""
    sheet_b: str = ""
    row_b: str = ""
    tag_a: str = ""
    tag_b: str = ""
    fuzzy_hint: str = ""

    def as_tuple(self) -> tuple[str, ...]:
        return (
            self.anomaly_type,
            self.item_id_norm,
            self.item_id_a,
            self.item_id_b,
            self.name_a,
            self.name_b,
            self.price_a,
            self.price_b,
            self.price_diff,
            self.qty_a,
            self.qty_b,
            self.qty_diff,
            self.sheet_a,
            self.row_a,
            self.sheet_b,
            self.row_b,
            self.tag_a,
            self.tag_b,
            self.fuzzy_hint,
        )


@dataclass
class ComparisonSummary:
    matched: int = 0
    missing_in_b: int = 0
    missing_in_a: int = 0
    price_mismatch: int = 0
    qty_mismatch: int = 0
    price_and_qty_mismatch: int = 0
    duplicate_in_a: int = 0
    duplicate_in_b: int = 0
    blank_skipped_a: int = 0
    blank_skipped_b: int = 0
    filtered_out_a: int = 0
    filtered_out_b: int = 0

    @property
    def total_anomalies(self) -> int:
        return (
            self.missing_in_b
            + self.missing_in_a
            + self.price_mismatch
            + self.qty_mismatch
            + self.price_and_qty_mismatch
            + self.duplicate_in_a
            + self.duplicate_in_b
        )


@dataclass
class ComparisonResult:
    anomalies: list[AnomalyRow]
    summary: ComparisonSummary
    matches: list[AnomalyRow] = field(default_factory=list)


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def _passes_filters(item: ItemRecord, filters: FilterConfig) -> bool:
    if filters.id_prefixes:
        prefixes = [normalize_id(p) for p in filters.id_prefixes if p.strip()]
        if prefixes and not any(item.item_id_norm.startswith(p) for p in prefixes):
            return False

    if filters.id_contains.strip():
        needle = normalize_id(filters.id_contains)
        if needle and needle not in item.item_id_norm:
            return False

    if filters.id_exclude_contains.strip():
        needle = normalize_id(filters.id_exclude_contains)
        if needle and needle in item.item_id_norm:
            return False

    for col_key, allowed in filters.tag_includes.items():
        if not allowed:
            continue
        col_idx = int(col_key)
        val = item.tags.get(col_idx, "")
        if val not in allowed:
            return False

    for col_key, excluded in filters.tag_excludes.items():
        if not excluded:
            continue
        col_idx = int(col_key)
        val = item.tags.get(col_idx, "")
        if val in excluded:
            return False

    return True


def extract_side_items(workbook: WorkbookData, side_cfg: FileSideConfig) -> SideExtraction:
    items: list[ItemRecord] = []
    blank_skipped = 0
    filtered_out = 0
    has_price = False
    has_qty = False

    for sname in side_cfg.selected_sheets:
        if sname not in workbook.sheet_names:
            continue
        layout = side_cfg.layouts.get(sname)
        if layout is None or layout.mapping.id_col is None:
            continue

        m = layout.mapping
        if m.price_col is not None:
            has_price = True
        if m.qty_col is not None:
            has_qty = True

        df = workbook.get_sheet(sname)
        ncols = df.width
        start = max(0, layout.data_start_row)
        if start >= df.height or m.id_col >= ncols:
            continue

        data_slice = df.slice(start)
        for offset, row in enumerate(data_slice.iter_rows()):
            raw_id = _clean_text(row[m.id_col])
            norm_id = normalize_id(raw_id)
            if not norm_id:
                blank_skipped += 1
                continue

            name = _clean_text(row[m.name_col]) if m.name_col is not None and m.name_col < ncols else ""
            price = (
                parse_decimal(row[m.price_col])
                if m.price_col is not None and m.price_col < ncols
                else None
            )
            qty = (
                parse_decimal(row[m.qty_col])
                if m.qty_col is not None and m.qty_col < ncols
                else None
            )
            tags = {
                tc: _clean_text(row[tc])
                for tc in m.tag_cols
                if tc < ncols
            }

            rec = ItemRecord(
                item_id_norm=norm_id,
                item_id_raw=raw_id,
                name=name,
                price=price,
                qty=qty,
                sheet=sname,
                excel_row=start + offset + 1,
                tags=tags,
            )
            if _passes_filters(rec, side_cfg.filters):
                items.append(rec)
            else:
                filtered_out += 1

    return SideExtraction(
        items=items,
        blank_id_skipped=blank_skipped,
        filtered_out=filtered_out,
        has_price_col=has_price,
        has_qty_col=has_qty,
    )


def discover_tag_values(
    workbook: WorkbookData, side_cfg: FileSideConfig
) -> dict[int, list[tuple[str, int]]]:
    counters: dict[int, Counter[str]] = defaultdict(Counter)
    for sname in side_cfg.selected_sheets:
        if sname not in workbook.sheet_names:
            continue
        layout = side_cfg.layouts.get(sname)
        if layout is None or layout.mapping.id_col is None or not layout.mapping.tag_cols:
            continue

        df = workbook.get_sheet(sname)
        ncols = df.width
        start = max(0, layout.data_start_row)
        if start >= df.height or layout.mapping.id_col >= ncols:
            continue

        id_col = layout.mapping.id_col
        tag_cols = [c for c in layout.mapping.tag_cols if c < ncols]
        for row in df.slice(start).iter_rows():
            if not normalize_id(_clean_text(row[id_col])):
                continue
            for tc in tag_cols:
                counters[tc][_clean_text(row[tc])] += 1

    return {
        col_idx: sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))
        for col_idx, cnt in counters.items()
    }


def _attach_fuzzy_hints(
    anomalies: list[AnomalyRow],
    missing_in_b: list[ItemRecord],
    missing_in_a: list[ItemRecord],
    threshold: int,
) -> None:
    if fuzz is None or rf_process is None or not missing_in_b or not missing_in_a:
        return

    b_choices = {i: rec.name for i, rec in enumerate(missing_in_b) if rec.name}
    a_choices = {i: rec.name for i, rec in enumerate(missing_in_a) if rec.name}
    if not a_choices or not b_choices:
        return

    hint_for_a: dict[str, str] = {}
    for rec_a in missing_in_b:
        if not rec_a.name:
            continue
        match = rf_process.extractOne(
            rec_a.name,
            a_choices,
            scorer=fuzz.token_sort_ratio,
            score_cutoff=threshold,
        )
        if match:
            _, score, idx = match
            cand = missing_in_a[idx]
            hint_for_a[rec_a.item_id_norm] = f"{cand.item_id_raw}: {cand.name} ({score:.0f}%)"

    hint_for_b: dict[str, str] = {}
    for rec_b in missing_in_a:
        if not rec_b.name:
            continue
        match = rf_process.extractOne(
            rec_b.name,
            b_choices,
            scorer=fuzz.token_sort_ratio,
            score_cutoff=threshold,
        )
        if match:
            _, score, idx = match
            cand = missing_in_b[idx]
            hint_for_b[rec_b.item_id_norm] = f"{cand.item_id_raw}: {cand.name} ({score:.0f}%)"

    for row in anomalies:
        if row.anomaly_type == "MISSING_IN_B":
            row.fuzzy_hint = hint_for_a.get(row.item_id_norm, "")
        elif row.anomaly_type == "MISSING_IN_A":
            row.fuzzy_hint = hint_for_b.get(row.item_id_norm, "")


def compare_sides(
    ext_a: SideExtraction,
    ext_b: SideExtraction,
    fuzzy_hints: bool = False,
    fuzzy_threshold: int = 80,
) -> ComparisonResult:
    map_a: dict[str, list[ItemRecord]] = defaultdict(list)
    map_b: dict[str, list[ItemRecord]] = defaultdict(list)
    for item in ext_a.items:
        map_a[item.item_id_norm].append(item)
    for item in ext_b.items:
        map_b[item.item_id_norm].append(item)

    anomalies: list[AnomalyRow] = []
    matches: list[AnomalyRow] = []
    summary = ComparisonSummary(
        blank_skipped_a=ext_a.blank_id_skipped,
        blank_skipped_b=ext_b.blank_id_skipped,
        filtered_out_a=ext_a.filtered_out,
        filtered_out_b=ext_b.filtered_out,
    )

    dup_keys_a: set[str] = set()
    dup_keys_b: set[str] = set()

    for key, recs in map_a.items():
        if len(recs) > 1:
            dup_keys_a.add(key)
            for rec in recs:
                summary.duplicate_in_a += 1
                anomalies.append(
                    AnomalyRow(
                        anomaly_type="DUPLICATE_IN_A",
                        item_id_norm=key,
                        item_id_a=rec.item_id_raw,
                        name_a=rec.name,
                        price_a=format_decimal(rec.price),
                        qty_a=format_decimal(rec.qty),
                        sheet_a=rec.sheet,
                        row_a=str(rec.excel_row),
                        tag_a=rec.tag_summary(),
                    )
                )

    for key, recs in map_b.items():
        if len(recs) > 1:
            dup_keys_b.add(key)
            for rec in recs:
                summary.duplicate_in_b += 1
                anomalies.append(
                    AnomalyRow(
                        anomaly_type="DUPLICATE_IN_B",
                        item_id_norm=key,
                        item_id_b=rec.item_id_raw,
                        name_b=rec.name,
                        price_b=format_decimal(rec.price),
                        qty_b=format_decimal(rec.qty),
                        sheet_b=rec.sheet,
                        row_b=str(rec.excel_row),
                        tag_b=rec.tag_summary(),
                    )
                )

    unique_a = {k: v[0] for k, v in map_a.items() if k not in dup_keys_a}
    unique_b = {k: v[0] for k, v in map_b.items() if k not in dup_keys_b}

    missing_in_b_recs: list[ItemRecord] = []
    missing_in_a_recs: list[ItemRecord] = []

    check_price = ext_a.has_price_col and ext_b.has_price_col
    check_qty = ext_a.has_qty_col and ext_b.has_qty_col

    for key, rec_a in unique_a.items():
        if key in dup_keys_b:
            continue
        rec_b = unique_b.get(key)
        if rec_b is None:
            summary.missing_in_b += 1
            missing_in_b_recs.append(rec_a)
            anomalies.append(
                AnomalyRow(
                    anomaly_type="MISSING_IN_B",
                    item_id_norm=key,
                    item_id_a=rec_a.item_id_raw,
                    name_a=rec_a.name,
                    price_a=format_decimal(rec_a.price),
                    qty_a=format_decimal(rec_a.qty),
                    sheet_a=rec_a.sheet,
                    row_a=str(rec_a.excel_row),
                    tag_a=rec_a.tag_summary(),
                )
            )
            continue

        price_differs = check_price and (rec_a.price != rec_b.price)
        qty_differs = check_qty and (rec_a.qty != rec_b.qty)

        if not price_differs and not qty_differs:
            summary.matched += 1
            matches.append(
                AnomalyRow(
                    anomaly_type="EXACT_MATCH",
                    item_id_norm=key,
                    item_id_a=rec_a.item_id_raw,
                    item_id_b=rec_b.item_id_raw,
                    name_a=rec_a.name,
                    name_b=rec_b.name,
                    price_a=format_decimal(rec_a.price),
                    price_b=format_decimal(rec_b.price),
                    price_diff="0" if check_price and rec_a.price is not None and rec_b.price is not None else "",
                    qty_a=format_decimal(rec_a.qty),
                    qty_b=format_decimal(rec_b.qty),
                    qty_diff="0" if check_qty and rec_a.qty is not None and rec_b.qty is not None else "",
                    sheet_a=rec_a.sheet,
                    row_a=str(rec_a.excel_row),
                    sheet_b=rec_b.sheet,
                    row_b=str(rec_b.excel_row),
                    tag_a=rec_a.tag_summary(),
                    tag_b=rec_b.tag_summary(),
                )
            )
            continue

        if price_differs and qty_differs:
            atype = "PRICE_AND_QTY_MISMATCH"
            summary.price_and_qty_mismatch += 1
        elif price_differs:
            atype = "PRICE_MISMATCH"
            summary.price_mismatch += 1
        else:
            atype = "QTY_MISMATCH"
            summary.qty_mismatch += 1

        p_diff = (
            format_decimal(rec_b.price - rec_a.price)
            if rec_a.price is not None and rec_b.price is not None
            else ""
        )
        q_diff = (
            format_decimal(rec_b.qty - rec_a.qty)
            if rec_a.qty is not None and rec_b.qty is not None
            else ""
        )

        anomalies.append(
            AnomalyRow(
                anomaly_type=atype,
                item_id_norm=key,
                item_id_a=rec_a.item_id_raw,
                item_id_b=rec_b.item_id_raw,
                name_a=rec_a.name,
                name_b=rec_b.name,
                price_a=format_decimal(rec_a.price),
                price_b=format_decimal(rec_b.price),
                price_diff=p_diff,
                qty_a=format_decimal(rec_a.qty),
                qty_b=format_decimal(rec_b.qty),
                qty_diff=q_diff,
                sheet_a=rec_a.sheet,
                row_a=str(rec_a.excel_row),
                sheet_b=rec_b.sheet,
                row_b=str(rec_b.excel_row),
                tag_a=rec_a.tag_summary(),
                tag_b=rec_b.tag_summary(),
            )
        )

    for key, rec_b in unique_b.items():
        if key in unique_a or key in dup_keys_a:
            continue
        summary.missing_in_a += 1
        missing_in_a_recs.append(rec_b)
        anomalies.append(
            AnomalyRow(
                anomaly_type="MISSING_IN_A",
                item_id_norm=key,
                item_id_b=rec_b.item_id_raw,
                name_b=rec_b.name,
                price_b=format_decimal(rec_b.price),
                qty_b=format_decimal(rec_b.qty),
                sheet_b=rec_b.sheet,
                row_b=str(rec_b.excel_row),
                tag_b=rec_b.tag_summary(),
            )
        )

    if fuzzy_hints:
        _attach_fuzzy_hints(anomalies, missing_in_b_recs, missing_in_a_recs, fuzzy_threshold)

    return ComparisonResult(anomalies=anomalies, summary=summary, matches=matches)
