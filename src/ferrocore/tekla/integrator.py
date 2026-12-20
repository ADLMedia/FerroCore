"""Automatic multi-version Tekla Structures integration installer for FerroCore."""

from __future__ import annotations

import shutil
import sys
import winreg
from dataclasses import dataclass, field
from pathlib import Path

from ferrocore.paths import get_install_root, get_resource_path, is_frozen

TEKLA_PROGRAMDATA_ROOT = Path(r"C:\ProgramData\Trimble\Tekla Structures")


@dataclass
class TeklaInstallReport:
    """Summary of deployed Tekla templates, macros and file associations."""

    versions_found: list[str] = field(default_factory=list)
    templates_deployed: list[str] = field(default_factory=list)
    macros_deployed: list[str] = field(default_factory=list)
    file_assoc_registered: bool = False
    warnings: list[str] = field(default_factory=list)


def _version_major(ver_name: str) -> float:
    try:
        return float(ver_name.split()[0])
    except Exception:
        return 2025.0


def select_template_variant(version_name: str) -> str:
    """Return 'v19' for legacy Tekla (< 2022) or 'modern' for Tekla 2022+."""
    return "v19" if _version_major(version_name) < 2022.0 else "modern"


def _find_reports_dirs(ver_dir: Path) -> list[Path]:
    """Find ReportsAndTemplates directories inside a Tekla version's Environments folder."""
    targets: list[Path] = []
    default_dir = ver_dir / "Environments" / "default" / "Steel" / "Detailing" / "ReportsAndTemplates"
    if default_dir.exists():
        targets.append(default_dir)
    # Legacy Tekla 19.0 layout: Environments\default\template or Environments\common\system
    env_dir = ver_dir / "Environments"
    if not targets and env_dir.exists():
        for cand in (
            env_dir / "default" / "template",
            env_dir / "common" / "system",
            env_dir / "Default" / "Steel" / "Detailing" / "ReportsAndTemplates",
        ):
            if cand.exists():
                targets.append(cand)
                break
    return targets


def _find_macros_dir(ver_dir: Path) -> Path | None:
    for cand in (
        ver_dir / "Environments" / "common" / "macros" / "modeling",
        ver_dir / "Environments" / "default" / "macros" / "modeling",
    ):
        if cand.exists():
            return cand
    return None


def register_file_association(exe_path: Path | None = None) -> bool:
    """Register .tmetraj -> FerroCore.exe in HKCU\\Software\\Classes (zero admin required)."""
    if exe_path is None:
        exe_path = Path(sys.executable).resolve() if is_frozen() else (get_install_root() / "run.py")

    if exe_path.suffix.lower() == ".exe":
        cmd = f'"{exe_path}" "%1"'
        icon_val = f'"{exe_path}",0'
    else:
        pyw = Path(sys.executable).with_name("pythonw.exe")
        runner = pyw if pyw.exists() else Path(sys.executable)
        cmd = f'"{runner}" "{exe_path}" "%1"'
        ico = get_resource_path("assets", "ferrocore.ico")
        icon_val = f'"{ico}"'

    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\.tmetraj") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "FerroCore.Document")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\FerroCore.Document") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "FerroCore Tekla Raporu")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\FerroCore.Document\DefaultIcon") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, icon_val)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\FerroCore.Document\shell\open\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\FerroCore") as k:
            winreg.SetValueEx(k, "InstallDir", 0, winreg.REG_SZ, str(exe_path.parent))
        return True
    except Exception:
        return False


def install_tekla_integration(
    tekla_root: Path = TEKLA_PROGRAMDATA_ROOT,
    *,
    register_assoc: bool = True,
) -> TeklaInstallReport:
    """Auto-detect all installed Tekla versions and deploy FerroCore .rpt templates & macros."""
    report = TeklaInstallReport()
    tpl_src = get_resource_path("tekla_integration", "templates")
    mac_src = get_resource_path("tekla_integration", "macros")

    if register_assoc:
        report.file_assoc_registered = register_file_association()

    if not tekla_root.exists():
        report.warnings.append(f"Tekla kurulum klasörü bulunamadı: {tekla_root}")
        return report

    for ver_dir in sorted(tekla_root.iterdir()):
        if not ver_dir.is_dir():
            continue
        ver_name = ver_dir.name
        if not any(ch.isdigit() for ch in ver_name):
            continue
        report.versions_found.append(ver_name)

        variant = select_template_variant(ver_name)
        if variant == "v19":
            tpl_pairs = [
                ("-- Teklif_Listesi_v19.tmetraj.rpt", "-- Teklif_Listesi.tmetraj.rpt"),
                ("-- Kesim_Listesi_v19.tmetraj.rpt", "-- Kesim_Listesi.tmetraj.rpt"),
                ("-- Panel_Listesi_v19.tmetraj.rpt", "-- Panel_Listesi.tmetraj.rpt"),
            ]
        else:
            tpl_pairs = [
                ("-- Teklif_Listesi.tmetraj.rpt", "-- Teklif_Listesi.tmetraj.rpt"),
                ("-- Kesim_Listesi.tmetraj.rpt", "-- Kesim_Listesi.tmetraj.rpt"),
                ("-- Panel_Listesi.tmetraj.rpt", "-- Panel_Listesi.tmetraj.rpt"),
            ]

        for rpt_dir in _find_reports_dirs(ver_dir):
            for src_name, dst_name in tpl_pairs:
                s = tpl_src / src_name
                if not s.exists():
                    continue
                try:
                    shutil.copy2(s, rpt_dir / dst_name)
                    report.templates_deployed.append(f"{ver_name}: {dst_name}")
                except Exception as exc:
                    report.warnings.append(f"{ver_name} şablon hatası ({dst_name}): {exc}")

        mac_dir = _find_macros_dir(ver_dir)
        if mac_dir and mac_src.exists():
            for mf in mac_src.iterdir():
                if mf.is_file() and mf.suffix.lower() in (".cs", ".bmp"):
                    try:
                        shutil.copy2(mf, mac_dir / mf.name)
                        if mf.suffix.lower() == ".cs":
                            report.macros_deployed.append(f"{ver_name}: {mf.name}")
                    except Exception as exc:
                        report.warnings.append(f"{ver_name} makro hatası ({mf.name}): {exc}")

    return report
