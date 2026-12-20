"""Multi-version Tekla Structures process discovery and Open API extraction service."""

from __future__ import annotations

import ctypes
import csv
import io
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ferrocore.core.models import TeklaDataset
from ferrocore.core.parser import parse_tmetraj
from ferrocore.paths import get_resource_path, get_temp_dir

SUPPORTED_VERSIONS = ("2026.0", "2025.0", "2023.0", "19.0")
TEKLA_PROGRAM_ROOT = Path(r"C:\Program Files\Tekla Structures")


def _bridges_root() -> Path:
    return get_resource_path("bridges")


@dataclass
class TeklaProcessWindow:
    """Running TeklaStructures.exe process + visible window title + API probe status."""

    pid: int
    version: str
    exe_path: str
    window_title: str
    model_name: str = ""
    model_path: str = ""
    api_connected: bool = False
    selected_count: int = 0
    same_version_count: int = 1
    bridge_available: bool = False


def _detect_version_from_path(exe_path: str) -> str:
    m = re.search(r"Tekla Structures\\(\d{2,4}\.\d)", exe_path, re.IGNORECASE)
    if m:
        return m.group(1)
    return ""


def _enumerate_windows_by_pid() -> dict[int, list[str]]:
    """Enumerate top-level window titles mapped by PID using Windows user32."""
    titles_by_pid: dict[int, list[str]] = {}
    user32 = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        titles_by_pid.setdefault(int(pid.value), []).append(title)
        return True

    user32.EnumWindows(WNDENUMPROC(callback), 0)
    return titles_by_pid


def _list_tekla_processes_raw() -> list[tuple[int, str]]:
    """Return list of (pid, exe_path) for running TeklaStructures.exe processes."""
    ps_cmd = (
        "Get-CimInstance Win32_Process -Filter \"Name='TeklaStructures.exe'\" "
        "| Select-Object ProcessId, ExecutablePath "
        "| ConvertTo-Csv -NoTypeInformation"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception:
        return []

    if proc.returncode != 0 or not proc.stdout.strip():
        return []

    results: list[tuple[int, str]] = []
    reader = csv.DictReader(io.StringIO(proc.stdout.strip()))
    for row in reader:
        try:
            pid = int(row.get("ProcessId", "0") or "0")
        except ValueError:
            continue
        exe_path = (row.get("ExecutablePath") or "").strip()
        if pid > 0:
            results.append((pid, exe_path))
    return results


def _bridge_exe_for_version(version: str) -> Path:
    return _bridges_root() / version / "TeklaBridge.exe"


def _tekla_bin_for_version(version: str) -> Path:
    modern_bin = TEKLA_PROGRAM_ROOT / version / "bin"
    if modern_bin.exists():
        return modern_bin
    legacy_plugins = TEKLA_PROGRAM_ROOT / version / "nt" / "bin" / "plugins"
    if legacy_plugins.exists():
        return legacy_plugins
    return modern_bin


def probe_version_api(version: str) -> dict:
    """Invoke TeklaBridge.exe info for a specific Tekla version."""
    bridge = _bridge_exe_for_version(version)
    if not bridge.exists():
        return {"connected": False, "bridge_available": False}

    tekla_bin = _tekla_bin_for_version(version)
    try:
        proc = subprocess.run(
            [str(bridge), "info", "--tekla-bin", str(tekla_bin)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=6,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception:
        return {"connected": False, "bridge_available": True}

    if proc.returncode != 0:
        return {"connected": False, "bridge_available": True}

    for line in reversed(proc.stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                data = json.loads(line)
                data["bridge_available"] = True
                return data
            except json.JSONDecodeError:
                pass
    return {"connected": False, "bridge_available": True}


def discover_tekla_sessions() -> list[TeklaProcessWindow]:
    """Discover all running Tekla sessions across versions and probe their Open APIs."""
    raw_procs = _list_tekla_processes_raw()
    win_map = _enumerate_windows_by_pid()

    version_counts: dict[str, int] = {}
    parsed: list[tuple[int, str, str, str]] = []
    for pid, exe_path in raw_procs:
        ver = _detect_version_from_path(exe_path)
        titles = win_map.get(pid, [])
        best_title = ""
        for t in titles:
            if "Tekla Structures" in t:
                best_title = t
                break
        if not best_title and titles:
            best_title = titles[0]
        version_counts[ver] = version_counts.get(ver, 0) + 1
        parsed.append((pid, ver, exe_path, best_title))

    api_cache: dict[str, dict] = {}
    for ver in {v for _, v, _, _ in parsed if v}:
        api_cache[ver] = probe_version_api(ver)

    assigned_api_versions: set[str] = set()
    # Pre-check which versions have a window title matching the API model stem
    title_matched_pids: set[int] = set()
    for pid, ver, _exe, title in parsed:
        probe = api_cache.get(ver, {})
        api_model = (probe.get("modelName") or "").strip()
        model_stem = api_model[:-4] if api_model.lower().endswith(".db1") else api_model
        if probe.get("connected") and model_stem and model_stem.lower() in title.lower():
            title_matched_pids.add(pid)
            assigned_api_versions.add(ver)

    sessions: list[TeklaProcessWindow] = []
    for pid, ver, exe_path, title in parsed:
        probe = api_cache.get(ver, {})
        bridge_exists = bool(ver and _bridge_exe_for_version(ver).exists())
        api_model = (probe.get("modelName") or "").strip()
        api_path = (probe.get("modelPath") or "").strip()
        api_conn = bool(probe.get("connected", False))
        sel_count = int(probe.get("selectedCount", 0) or 0)

        if api_conn:
            if pid in title_matched_pids:
                matches_api = True
            elif ver not in assigned_api_versions:
                matches_api = True
                assigned_api_versions.add(ver)
            else:
                matches_api = False
        else:
            matches_api = False

        sessions.append(
            TeklaProcessWindow(
                pid=pid,
                version=ver or "Bilinmiyor",
                exe_path=exe_path,
                window_title=title or f"Tekla Structures {ver} (PID {pid})",
                model_name=api_model if matches_api else "",
                model_path=api_path if matches_api else "",
                api_connected=matches_api,
                selected_count=sel_count if matches_api else 0,
                same_version_count=version_counts.get(ver, 1),
                bridge_available=bridge_exists,
            )
        )

    return sessions


def extract_from_tekla_api(
    version: str,
    scope: str = "selected",
    include_part_bolts: bool = True,
    out_file: Optional[Path] = None,
) -> TeklaDataset:
    """Extract parts and bolts from the active Tekla session of the given version."""
    bridge = _bridge_exe_for_version(version)
    if not bridge.exists():
        raise FileNotFoundError(
            f"Tekla {version} API köprüsü bulunamadı: {bridge}"
        )

    tekla_bin = _tekla_bin_for_version(version)
    if out_file is None:
        out_dir = get_temp_dir()
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"_live_api_{version}.tmetraj"

    cmd = [
        str(bridge),
        "extract",
        "--tekla-bin",
        str(tekla_bin),
        "--scope",
        scope,
        "--include-part-bolts",
        "true" if include_part_bolts else "false",
        "--out",
        str(out_file),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "Bilinmeyen Open API hatası").strip()
        raise RuntimeError(err)

    dataset = parse_tmetraj(out_file)
    if not dataset.metadata.tekla_version:
        dataset.metadata.tekla_version = version
    return dataset


def find_recent_tmetraj_reports(max_items: int = 20) -> list[Path]:
    """Scan standard Tekla model folders for recent .tmetraj report exports."""
    roots = [
        Path(r"C:\TeklaStructuresModels"),
        get_resource_path("sample_data"),
    ]
    found: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*.tmetraj"):
            if p.name.startswith("_live_api_"):
                continue
            found.append(p)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found[:max_items]
