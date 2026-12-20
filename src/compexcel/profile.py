from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

import yaml


@dataclass
class ColumnMapping:
    id_col: int | None = None
    price_col: int | None = None
    qty_col: int | None = None
    name_col: int | None = None
    tag_cols: list[int] = field(default_factory=list)


@dataclass
class SheetLayoutConfig:
    header_row: int = 0
    data_start_row: int = 1
    mapping: ColumnMapping = field(default_factory=ColumnMapping)


@dataclass
class FilterConfig:
    # Keys are stringified column indices (e.g. "30") for JSON/YAML compatibility.
    tag_includes: dict[str, list[str]] = field(default_factory=dict)
    tag_excludes: dict[str, list[str]] = field(default_factory=dict)
    id_prefixes: list[str] = field(default_factory=list)
    id_contains: str = ""
    id_exclude_contains: str = ""


@dataclass
class FileSideConfig:
    path: str = ""
    selected_sheets: list[str] = field(default_factory=list)
    layouts: dict[str, SheetLayoutConfig] = field(default_factory=dict)
    filters: FilterConfig = field(default_factory=FilterConfig)


@dataclass
class ComparisonProfile:
    name: str = "Default"
    language: str = "en"
    fuzzy_hints: bool = False
    fuzzy_threshold: int = 80
    side_a: FileSideConfig = field(default_factory=FileSideConfig)
    side_b: FileSideConfig = field(default_factory=FileSideConfig)


def _mapping_from_dict(data: dict[str, Any] | None) -> ColumnMapping:
    if not data:
        return ColumnMapping()
    return ColumnMapping(
        id_col=data.get("id_col"),
        price_col=data.get("price_col"),
        qty_col=data.get("qty_col"),
        name_col=data.get("name_col"),
        tag_cols=[int(c) for c in data.get("tag_cols", [])],
    )


def _layout_from_dict(data: dict[str, Any] | None) -> SheetLayoutConfig:
    if not data:
        return SheetLayoutConfig()
    return SheetLayoutConfig(
        header_row=int(data.get("header_row", 0)),
        data_start_row=int(data.get("data_start_row", 1)),
        mapping=_mapping_from_dict(data.get("mapping")),
    )


def _filters_from_dict(data: dict[str, Any] | None) -> FilterConfig:
    if not data:
        return FilterConfig()
    return FilterConfig(
        tag_includes={str(k): [str(x) for x in v] for k, v in data.get("tag_includes", {}).items()},
        tag_excludes={str(k): [str(x) for x in v] for k, v in data.get("tag_excludes", {}).items()},
        id_prefixes=[str(x) for x in data.get("id_prefixes", [])],
        id_contains=str(data.get("id_contains", "")),
        id_exclude_contains=str(data.get("id_exclude_contains", "")),
    )


def _side_from_dict(data: dict[str, Any] | None) -> FileSideConfig:
    if not data:
        return FileSideConfig()
    layouts = {
        str(sname): _layout_from_dict(lcfg)
        for sname, lcfg in data.get("layouts", {}).items()
    }
    return FileSideConfig(
        path=str(data.get("path", "")),
        selected_sheets=[str(s) for s in data.get("selected_sheets", [])],
        layouts=layouts,
        filters=_filters_from_dict(data.get("filters")),
    )


def load_profile(path: str | Path) -> ComparisonProfile:
    p = Path(path)
    raw_text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(raw_text)
    else:
        data = yaml.safe_load(raw_text) or {}

    return ComparisonProfile(
        name=str(data.get("name", p.stem)),
        language=str(data.get("language", "en")),
        fuzzy_hints=bool(data.get("fuzzy_hints", False)),
        fuzzy_threshold=int(data.get("fuzzy_threshold", 80)),
        side_a=_side_from_dict(data.get("side_a")),
        side_b=_side_from_dict(data.get("side_b")),
    )


def save_profile(profile: ComparisonProfile, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(profile)
    if p.suffix.lower() == ".json":
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        p.write_text(
            yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
