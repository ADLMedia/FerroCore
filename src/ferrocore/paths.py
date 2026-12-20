"""Frozen-safe (PyInstaller) and writable AppData path resolution for FerroCore."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from ferrocore import APP_NAME


def is_frozen() -> bool:
    """Return True when running from a PyInstaller-built FerroCore.exe."""
    return bool(getattr(sys, "frozen", False))


def get_install_root() -> Path:
    """Return the root directory of the installation (exe folder or repo root)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def get_resource_path(*parts: str) -> Path:
    """Resolve a bundled read-only asset/bridge/template path in both dev and frozen modes."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            cand = Path(meipass).joinpath(*parts)
            if cand.exists():
                return cand
        exe_cand = Path(sys.executable).resolve().parent.joinpath(*parts)
        if exe_cand.exists():
            return exe_cand
    return get_install_root().joinpath(*parts)


def get_app_data_dir() -> Path:
    """Return writable per-user AppData directory (%LOCALAPPDATA%\\FerroCore)."""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        d = Path(base) / APP_NAME
    else:
        d = Path.home() / f".{APP_NAME.lower()}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_db_path() -> Path:
    """Return default SQLite database file path."""
    return get_app_data_dir() / "ferrocore.db"


def get_temp_dir() -> Path:
    """Return writable temp directory for live Tekla API extracts."""
    d = get_app_data_dir() / "temp"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_branding_dir() -> Path:
    """Return writable branding directory for persisted company logo & signature images."""
    d = get_app_data_dir() / "branding"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_default_exports_dir(subfolder: str = "") -> Path:
    """Return default Documents\\FerroCore export directory."""
    docs = Path.home() / "Documents" / APP_NAME
    if subfolder:
        docs = docs / subfolder
    docs.mkdir(parents=True, exist_ok=True)
    return docs
