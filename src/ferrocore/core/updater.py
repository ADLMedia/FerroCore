"""Zero-dependency GitHub Releases update checker for FerroCore."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

GITHUB_REPO = "ADLMedia/FerroCore"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
LATEST_RELEASE_WEB = f"https://github.com/{GITHUB_REPO}/releases/latest"


@dataclass(frozen=True)
class UpdateCheckResult:
    """Result of checking GitHub Releases for a newer FerroCore version."""

    current_version: str
    latest_version: str = ""
    update_available: bool = False
    release_url: str = LATEST_RELEASE_WEB
    setup_download_url: str = ""
    release_notes: str = ""
    error: str = ""


def parse_semver(ver: str) -> tuple[int, int, int]:
    """Parse semantic version string like 'v1.2.0' or '1.2.0' into (major, minor, patch)."""
    cleaned = (ver or "").strip().lstrip("vV")
    m = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?", cleaned)
    if not m:
        return (0, 0, 0)
    return (
        int(m.group(1) or 0),
        int(m.group(2) or 0),
        int(m.group(3) or 0),
    )


def check_for_updates(current_version: str, *, timeout: float = 6.0) -> UpdateCheckResult:
    """Query GitHub latest release API safely (never raises; returns error field on failure)."""
    req = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"FerroCore/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        return UpdateCheckResult(
            current_version=current_version,
            error=str(exc),
        )

    tag = str(data.get("tag_name") or "").strip()
    latest_ver = tag.lstrip("vV")
    html_url = str(data.get("html_url") or LATEST_RELEASE_WEB).strip()
    body = str(data.get("body") or "").strip()

    setup_url = ""
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            setup_url = str(asset.get("browser_download_url") or "")
            break

    is_newer = parse_semver(latest_ver) > parse_semver(current_version)
    return UpdateCheckResult(
        current_version=current_version,
        latest_version=latest_ver or current_version,
        update_available=is_newer,
        release_url=html_url,
        setup_download_url=setup_url or html_url,
        release_notes=body,
    )
