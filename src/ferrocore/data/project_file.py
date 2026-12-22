"""`.ferro` project file: the part list plus everything the user entered for one job.

The file is gzip-compressed JSON. It holds no local paths and no company details, so it can be
handed to someone else as it is.
"""

from __future__ import annotations

import gzip
import json
import os
import time
import uuid
import zlib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, TypeVar

from ferrocore import __version__
from ferrocore.core.models import ProjectMetadata, RawFastenerRecord, RawPartRecord, RuleSettings, TeklaDataset
from ferrocore.data.stock_repository import BaseStockRepository, StockEntry

PROJECT_SUFFIX = ".ferro"
FORMAT = "ferrocore-project"
FORMAT_VERSION = 1
_MAX_BYTES = 300 * 1024 * 1024
_LOCAL_META = ("source_file", "model_path")

T = TypeVar("T")


class ProjectFileError(ValueError):
    """The file is not a readable project; `code` is 'invalid' or 'newer'."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class ProjectData:
    dataset: TeklaDataset = field(default_factory=TeklaDataset)
    rules: RuleSettings = field(default_factory=RuleSettings)
    stock: dict[str, StockEntry] = field(default_factory=dict)
    excluded_profiles: list[str] = field(default_factory=list)
    panel_names: dict[str, str] = field(default_factory=dict)
    split_by_material: bool = False

    def without_prices(self) -> ProjectData:
        stock = {k: StockEntry(**{**asdict(v), "unit_price": 0.0}) for k, v in self.stock.items()}
        return ProjectData(self.dataset, self.rules, stock, self.excluded_profiles, self.panel_names, self.split_by_material)

    def to_json(self) -> str:
        """Canonical text: equal content always gives the same string."""
        meta = {k: v for k, v in asdict(self.dataset.metadata).items() if k not in _LOCAL_META}
        blank = StockEntry(key="")
        stock = {}
        for key, entry in self.stock.items():
            values = {k: v for k, v in asdict(entry).items() if k != "key" and v != getattr(blank, k)}
            if values:
                stock[key] = values
        body = {
            "metadata": meta,
            "parts": [asdict(p) for p in self.dataset.parts],
            "fasteners": [asdict(f) for f in self.dataset.fasteners],
            "rules": asdict(self.rules),
            "stock": stock,
            "excluded_profiles": sorted(self.excluded_profiles),
            "panel_names": self.panel_names,
            "split_by_material": self.split_by_material,
        }
        return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _build(cls: type[T], data: Any, **extra: Any) -> T:
    """Create a dataclass from JSON, ignoring unknown keys and converting to the field types."""
    if not isinstance(data, dict):
        raise TypeError(cls.__name__)
    kinds = {"str": str, "int": int, "float": float, "bool": bool}
    values = dict(extra)
    for f in fields(cls):  # type: ignore[arg-type]
        if f.name not in data:
            continue
        val, kind = data[f.name], str(f.type)
        if kind in kinds:
            val = kinds[kind](val)
        elif kind.startswith("list"):
            val = [str(x) for x in val]
        elif val is not None:  # Optional[float]
            val = float(val)
        values[f.name] = val
    return cls(**values)


def write_project(path: str | Path, project: ProjectData, *, handout: bool = False) -> None:
    """Write next to the target and swap it in, so an interrupted save never damages the old file.

    `handout` marks a copy made for others; it is never taken for the model's own project.
    """
    target = Path(path)
    head = json.dumps({"format": FORMAT, "version": FORMAT_VERSION, "app": __version__, "handout": handout})
    text = f'{head[:-1]}, "project": {project.to_json()}}}'
    tmp = target.with_name(f".{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
        for attempt in range(6):
            try:
                os.replace(tmp, target)
                return
            except PermissionError:  # briefly locked by a sync client or virus scanner
                if attempt == 5:
                    raise
                time.sleep(0.15)
    finally:
        tmp.unlink(missing_ok=True)


def _read_doc(path: str | Path) -> dict:
    raw = Path(path).read_bytes()
    try:
        unpack = zlib.decompressobj(wbits=31)
        text = unpack.decompress(raw, _MAX_BYTES)
        if unpack.unconsumed_tail or not unpack.eof:
            raise ProjectFileError("invalid")
        doc = json.loads(text)
        if not isinstance(doc, dict) or doc.get("format") != FORMAT:
            raise ProjectFileError("invalid")
        if int(doc["version"]) > FORMAT_VERSION:
            raise ProjectFileError("newer")
        return doc
    except ProjectFileError:
        raise
    except (zlib.error, ValueError, KeyError, TypeError) as exc:
        raise ProjectFileError("invalid") from exc


def is_handout(path: str | Path) -> bool:
    try:
        return bool(_read_doc(path).get("handout"))
    except (ProjectFileError, OSError):
        return True


def read_project(path: str | Path) -> ProjectData:
    doc = _read_doc(path)
    try:
        body = doc["project"]
        dataset = TeklaDataset(
            metadata=_build(ProjectMetadata, {k: v for k, v in body["metadata"].items() if k not in _LOCAL_META}),
            parts=[_build(RawPartRecord, p) for p in body["parts"]],
            fasteners=[_build(RawFastenerRecord, f) for f in body["fasteners"]],
        )
        return ProjectData(
            dataset=dataset,
            rules=_build(RuleSettings, body["rules"]),
            stock={str(k): _build(StockEntry, v, key=str(k)) for k, v in body["stock"].items()},
            excluded_profiles=[str(x) for x in body["excluded_profiles"]],
            panel_names={str(k): str(v) for k, v in body["panel_names"].items()},
            split_by_material=bool(body.get("split_by_material", False)),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ProjectFileError("invalid") from exc


def fill_stock(repo: BaseStockRepository, stock: dict[str, StockEntry]) -> None:
    """Replace the repository content; nothing of a previous job may stay behind."""
    repo.clear_all()
    for key, e in stock.items():
        repo.set_stock_m(key, e.stock_m)
        repo.set_stock_kg(key, e.stock_kg)
        repo.set_custom_bar_m(key, e.custom_bar_m)
        repo.set_unit_price(key, e.unit_price)


def same_list(a: TeklaDataset, b: TeklaDataset) -> bool:
    return a.parts == b.parts and a.fasteners == b.fasteners


def model_folder(report: Path) -> Path | None:
    """Tekla model folder of a report saved in <model>\\Reports."""
    folder = report.resolve().parent.parent
    try:
        return folder if any(folder.glob("*.db1")) else None
    except OSError:
        return None
