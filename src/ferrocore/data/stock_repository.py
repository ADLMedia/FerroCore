"""Stock repository abstraction with session-memory default and SQLite readiness."""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class StockEntry:
    """Editable stock, commercial bar override, and pricing per item key."""

    key: str
    stock_m: float = 0.0
    stock_kg: float = 0.0
    custom_bar_m: Optional[float] = None
    unit_price: float = 0.0
    notes: str = ""


class BaseStockRepository(ABC):
    """Abstract stock store allowing seamless swap from session RAM to SQLite."""

    @abstractmethod
    def get_entry(self, key: str) -> StockEntry:
        """Return a copy or existing StockEntry for the given key."""

    @abstractmethod
    def set_stock_m(self, key: str, value: float) -> None:
        """Set available stock in meters for a linear profile or gijon."""

    @abstractmethod
    def set_stock_kg(self, key: str, value: float) -> None:
        """Set available stock in kg for plates."""

    @abstractmethod
    def set_custom_bar_m(self, key: str, value: Optional[float]) -> None:
        """Override commercial bar length in meters (None restores default rule)."""

    @abstractmethod
    def set_unit_price(self, key: str, value: float) -> None:
        """Set unit price per kg."""

    @abstractmethod
    def all_entries(self) -> dict[str, StockEntry]:
        """Return all stored entries keyed by item key."""

    @abstractmethod
    def clear_stock_only(self) -> None:
        """Reset stock quantities to zero while keeping prices and bar overrides."""

    @abstractmethod
    def clear_all(self) -> None:
        """Clear every stock, bar override, and price entry."""

    def export_json(self, path: str | Path) -> None:
        """Export current stock entries to JSON."""
        payload = {k: asdict(v) for k, v in self.all_entries().items()}
        Path(path).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def import_json(self, path: str | Path) -> None:
        """Load stock entries from JSON."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        for key, item in raw.items():
            self.set_stock_m(key, float(item.get("stock_m", 0.0) or 0.0))
            self.set_stock_kg(key, float(item.get("stock_kg", 0.0) or 0.0))
            cb = item.get("custom_bar_m")
            self.set_custom_bar_m(key, float(cb) if cb is not None else None)
            self.set_unit_price(key, float(item.get("unit_price", 0.0) or 0.0))


class SessionMemoryStockRepository(BaseStockRepository):
    """In-memory stock repository active for the current session only."""

    def __init__(self) -> None:
        self._entries: dict[str, StockEntry] = {}

    def _ensure(self, key: str) -> StockEntry:
        if key not in self._entries:
            self._entries[key] = StockEntry(key=key)
        return self._entries[key]

    def get_entry(self, key: str) -> StockEntry:
        entry = self._entries.get(key)
        if entry is None:
            return StockEntry(key=key)
        return StockEntry(**asdict(entry))

    def set_stock_m(self, key: str, value: float) -> None:
        self._ensure(key).stock_m = max(0.0, float(value))

    def set_stock_kg(self, key: str, value: float) -> None:
        self._ensure(key).stock_kg = max(0.0, float(value))

    def set_custom_bar_m(self, key: str, value: Optional[float]) -> None:
        entry = self._ensure(key)
        entry.custom_bar_m = None if value is None else max(0.0, float(value))

    def set_unit_price(self, key: str, value: float) -> None:
        self._ensure(key).unit_price = max(0.0, float(value))

    def all_entries(self) -> dict[str, StockEntry]:
        return {k: StockEntry(**asdict(v)) for k, v in self._entries.items()}

    def clear_stock_only(self) -> None:
        for entry in self._entries.values():
            entry.stock_m = 0.0
            entry.stock_kg = 0.0

    def clear_all(self) -> None:
        self._entries.clear()


class SqliteStockRepository(BaseStockRepository):
    """Persistent SQLite warehouse stock store (ready for future activation)."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS warehouse_stock (
                        item_key TEXT PRIMARY KEY,
                        stock_m REAL NOT NULL DEFAULT 0.0,
                        stock_kg REAL NOT NULL DEFAULT 0.0,
                        custom_bar_m REAL NULL,
                        unit_price REAL NOT NULL DEFAULT 0.0,
                        notes TEXT NOT NULL DEFAULT '',
                        updated_at TEXT NOT NULL
                    )
                    """
                )

    def _upsert(
        self,
        key: str,
        *,
        stock_m: Optional[float] = None,
        stock_kg: Optional[float] = None,
        custom_bar_m: Optional[float] = None,
        update_bar_m: bool = False,
        unit_price: Optional[float] = None,
    ) -> None:
        current = self.get_entry(key)
        new_m = max(0.0, float(stock_m)) if stock_m is not None else current.stock_m
        new_kg = max(0.0, float(stock_kg)) if stock_kg is not None else current.stock_kg
        new_bar = (
            (None if custom_bar_m is None else max(0.0, float(custom_bar_m)))
            if update_bar_m
            else current.custom_bar_m
        )
        new_price = (
            max(0.0, float(unit_price)) if unit_price is not None else current.unit_price
        )
        now = datetime.now().isoformat(timespec="seconds")
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO warehouse_stock
                        (item_key, stock_m, stock_kg, custom_bar_m, unit_price, notes, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(item_key) DO UPDATE SET
                        stock_m = excluded.stock_m,
                        stock_kg = excluded.stock_kg,
                        custom_bar_m = excluded.custom_bar_m,
                        unit_price = excluded.unit_price,
                        updated_at = excluded.updated_at
                    """,
                    (key, new_m, new_kg, new_bar, new_price, current.notes, now),
                )

    def get_entry(self, key: str) -> StockEntry:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT item_key, stock_m, stock_kg, custom_bar_m, unit_price, notes
                FROM warehouse_stock WHERE item_key = ?
                """,
                (key,),
            ).fetchone()
        if not row:
            return StockEntry(key=key)
        return StockEntry(
            key=row[0],
            stock_m=float(row[1]),
            stock_kg=float(row[2]),
            custom_bar_m=float(row[3]) if row[3] is not None else None,
            unit_price=float(row[4]),
            notes=row[5] or "",
        )

    def set_stock_m(self, key: str, value: float) -> None:
        self._upsert(key, stock_m=value)

    def set_stock_kg(self, key: str, value: float) -> None:
        self._upsert(key, stock_kg=value)

    def set_custom_bar_m(self, key: str, value: Optional[float]) -> None:
        self._upsert(key, custom_bar_m=value, update_bar_m=True)

    def set_unit_price(self, key: str, value: float) -> None:
        self._upsert(key, unit_price=value)

    def all_entries(self) -> dict[str, StockEntry]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT item_key, stock_m, stock_kg, custom_bar_m, unit_price, notes
                FROM warehouse_stock
                """
            ).fetchall()
        return {
            r[0]: StockEntry(
                key=r[0],
                stock_m=float(r[1]),
                stock_kg=float(r[2]),
                custom_bar_m=float(r[3]) if r[3] is not None else None,
                unit_price=float(r[4]),
                notes=r[5] or "",
            )
            for r in rows
        }

    def clear_stock_only(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute("UPDATE warehouse_stock SET stock_m = 0.0, stock_kg = 0.0")

    def clear_all(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute("DELETE FROM warehouse_stock")


def create_stock_repository(
    persistent: bool = False, db_path: Optional[str | Path] = None
) -> BaseStockRepository:
    """Factory returning session-memory stock by default, or SQLite if enabled."""
    if persistent:
        resolved = Path(db_path) if db_path else Path("stock_warehouse.db")
        return SqliteStockRepository(resolved)
    return SessionMemoryStockRepository()
