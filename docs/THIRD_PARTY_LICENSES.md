# Third-Party Licenses & Notices

FerroCore itself is licensed under the **MIT License** (see [LICENSE](../LICENSE)).
The compiled Windows distribution (`FerroCore.exe` / `FerroCore_Setup_vX.Y.Z.exe`) bundles or interfaces with the following third-party software components (matching `requirements.txt`, `requirements-dev.txt`, and `pyproject.toml`):

| Component | License | Usage in FerroCore | Project / Source |
| :--- | :--- | :--- | :--- |
| **PySide6 / Qt for Python** (`PySide6`, `PySide6-Essentials`, `PySide6-Addons`, `shiboken6`) | LGPL-3.0 | Desktop GUI (`QtWidgets`), 2D CAD vector rendering (`QPainter`), 300 DPI PDF generation (`QPdfWriter`). Dynamically linked via PySide6 shared libraries (`requirements.txt`, `pyproject.toml`). | https://wiki.qt.io/Qt_for_Python |
| **PyInstaller** | GPL-2.0 with Bootloader Exception | Dev/build tool packaging Python runtime & dependencies into standalone Windows executable (`FerroCore.exe`) (`requirements-dev.txt`, `pyproject.toml`). | https://pyinstaller.org/ |
| **setuptools** | MIT License | Python PEP 517/518 build-system backend declared in `pyproject.toml` (build-time only, not bundled). | https://setuptools.pypa.io/ |
| **Python 3.13 Standard Library** | PSF License 2.0 | Core runtime, `sqlite3`, `xml`, `zipfile`, `winreg`, `ctypes`. | https://www.python.org/ |
| **SQLite** | Public Domain | Local versioned settings, project history & warehouse database (`%LOCALAPPDATA%\FerroCore\ferrocore.db`). | https://www.sqlite.org/ |
| **Tekla Structures Open API** | Proprietary (Trimble Solutions Corporation) | **Not bundled.** Loaded dynamically at runtime from the end user's own licensed Tekla Structures installation (`19.0`–`2026.0`) via `AssemblyResolve` in `TeklaBridge.cs`. | https://developer.tekla.com/ |
| **.NET Framework 4.8** | Microsoft Windows OS Component | Pre-installed Windows runtime used by `TeklaBridge.exe` and `FerroCore_Setup_vX.Y.Z.exe`. | https://dotnet.microsoft.com/ |

## LGPL-3.0 Compliance Notice (PySide6 / Qt)
In accordance with the GNU Lesser General Public License v3.0 (LGPL-3.0), PySide6 and Qt shared libraries are distributed dynamically inside the `_internal/PySide6/` directory of the installation, allowing users to inspect or replace the Qt libraries independently. The complete source code of FerroCore is openly available in this repository.
