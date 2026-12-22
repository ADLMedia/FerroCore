"""Versioned SQLite application database for FerroCore (%LOCALAPPDATA%\\FerroCore\\ferrocore.db)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from ferrocore.core.models import CompanyProfile, RuleSettings
from ferrocore.paths import get_db_path

SCHEMA_VERSION = 1


class FerroCoreDatabase:
    """Future-proof versioned SQLite store for settings, rules, prices, history & custom profiles."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._apply_migrations()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _apply_migrations(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
                cur = int(row[0]) if row and row[0] is not None else 0

                if cur < 1:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS app_settings (
                            key TEXT PRIMARY KEY,
                            value_json TEXT NOT NULL,
                            updated_at TEXT NOT NULL
                        )
                        """
                    )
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
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS recent_projects (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            file_path TEXT UNIQUE NOT NULL,
                            project_name TEXT NOT NULL DEFAULT '',
                            stage_name TEXT NOT NULL DEFAULT '',
                            report_mode TEXT NOT NULL DEFAULT 'TEKLIF',
                            tekla_version TEXT NOT NULL DEFAULT '',
                            last_opened_at TEXT NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS export_history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            export_type TEXT NOT NULL,
                            project_name TEXT NOT NULL DEFAULT '',
                            source_path TEXT NOT NULL DEFAULT '',
                            output_path TEXT NOT NULL,
                            piece_count INTEGER NOT NULL DEFAULT 0,
                            total_weight_kg REAL NOT NULL DEFAULT 0.0,
                            created_at TEXT NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS custom_profiles (
                            profile_name TEXT PRIMARY KEY,
                            family TEXT NOT NULL,
                            h REAL NOT NULL,
                            b REAL NOT NULL,
                            tw REAL NOT NULL,
                            tf REAL NOT NULL,
                            weight_m REAL NOT NULL DEFAULT 0.0,
                            updated_at TEXT NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                        (1, datetime.now().isoformat(timespec="seconds")),
                    )

    def get_schema_version(self) -> int:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    # --- Key-value app settings ---

    def get_setting(self, key: str, default: Any = None) -> Any:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT value_json FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
        if not row:
            return default
        try:
            return json.loads(row[0])
        except Exception:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        payload = json.dumps(value, ensure_ascii=False)
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO app_settings (key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at = excluded.updated_at
                    """,
                    (key, payload, now),
                )

    def load_rules(self) -> RuleSettings:
        """Load persisted RuleSettings merged cleanly with defaults."""
        defaults = RuleSettings()
        saved = self.get_setting("rules")
        if not isinstance(saved, dict):
            return defaults
        data = asdict(defaults)
        for k, v in saved.items():
            if k in data:
                data[k] = v
        return RuleSettings(**data)

    def save_rules(self, rules: RuleSettings) -> None:
        """Persist RuleSettings to SQLite."""
        self.set_setting("rules", asdict(rules))

    def load_company_profile(self) -> CompanyProfile:
        """Load persisted CompanyProfile merged cleanly with defaults."""
        defaults = CompanyProfile()
        saved = self.get_setting("company_profile")
        if not isinstance(saved, dict):
            return defaults
        data = asdict(defaults)
        for k, v in saved.items():
            if k in data and isinstance(v, str):
                data[k] = v
        return CompanyProfile(**data)

    def save_company_profile(self, profile: CompanyProfile) -> None:
        """Persist CompanyProfile to SQLite."""
        self.set_setting("company_profile", asdict(profile))

    def load_panel_name_map(self) -> dict[str, str]:
        """Load previously used PNL* -> custom panel display name mappings."""
        saved = self.get_setting("panel_name_map")
        if not isinstance(saved, dict):
            return {}
        return {str(k): str(v) for k, v in saved.items() if str(k).strip() and str(v).strip()}

    def save_panel_name_map(self, mapping: dict[str, str]) -> None:
        """Merge and persist PNL* -> custom panel display name mappings."""
        merged = self.load_panel_name_map()
        for k, v in mapping.items():
            ks, vs = str(k).strip(), str(v).strip()
            if ks and vs:
                merged[ks] = vs
        self.set_setting("panel_name_map", merged)

    def load_languages(self) -> tuple[str, str]:
        """Return (ui_lang, report_lang) normalized to ('tr' | 'en' | 'de')."""
        from ferrocore.i18n import normalize_lang

        ui = normalize_lang(self.get_setting("ui_lang", "tr"))
        rep = normalize_lang(self.get_setting("report_lang", ui))
        return ui, rep

    def save_languages(self, ui_lang: str, report_lang: str) -> tuple[str, str]:
        """Persist independent UI language and report output language."""
        from ferrocore.i18n import normalize_lang

        ui = normalize_lang(ui_lang)
        rep = normalize_lang(report_lang)
        self.set_setting("ui_lang", ui)
        self.set_setting("report_lang", rep)
        return ui, rep

    # --- Recent projects & export audit log ---

    def record_recent_project(
        self,
        file_path: str | Path,
        project_name: str = "",
        stage_name: str = "",
        report_mode: str = "TEKLIF",
        tekla_version: str = "",
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        fp = str(Path(file_path))
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO recent_projects
                        (file_path, project_name, stage_name, report_mode, tekla_version, last_opened_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(file_path) DO UPDATE SET
                        project_name = excluded.project_name,
                        stage_name = excluded.stage_name,
                        report_mode = excluded.report_mode,
                        tekla_version = excluded.tekla_version,
                        last_opened_at = excluded.last_opened_at
                    """,
                    (fp, project_name, stage_name, report_mode, tekla_version, now),
                )

    def list_recent_projects(self, limit: int = 15) -> list[dict[str, str]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT file_path, project_name, stage_name, report_mode, tekla_version, last_opened_at
                FROM recent_projects
                ORDER BY last_opened_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "file_path": r[0],
                "project_name": r[1],
                "stage_name": r[2],
                "report_mode": r[3],
                "tekla_version": r[4],
                "last_opened_at": r[5],
            }
            for r in rows
        ]

    def record_export(
        self,
        export_type: str,
        project_name: str,
        output_path: str | Path,
        *,
        source_path: str | Path = "",
        piece_count: int = 0,
        total_weight_kg: float = 0.0,
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO export_history
                        (export_type, project_name, source_path, output_path, piece_count, total_weight_kg, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        export_type,
                        project_name,
                        str(source_path) if source_path else "",
                        str(output_path),
                        int(piece_count),
                        float(total_weight_kg),
                        now,
                    ),
                )

    def list_export_history(self, limit: int = 30) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT export_type, project_name, source_path, output_path, piece_count, total_weight_kg, created_at
                FROM export_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "export_type": r[0],
                "project_name": r[1],
                "source_path": r[2],
                "output_path": r[3],
                "piece_count": r[4],
                "total_weight_kg": r[5],
                "created_at": r[6],
            }
            for r in rows
        ]
