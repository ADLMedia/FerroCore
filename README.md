<p align="center">
  <strong>English</strong> | <a href="docs/README.tr.md">Türkçe</a> | <a href="docs/README.de.md">Deutsch</a>
</p>

<p align="center">
  <img src="assets/ferrocore.png" alt="FerroCore Logo" width="110" />
</p>

<h1 align="center">FerroCore</h1>

<p align="center">
  <strong>Structural Steel Estimation, Stock Deduction, 2D CAD Cutting List & Panel List Suite for Tekla Structures (19.0 – 2026.0)</strong>
</p>

<p align="center">
  <a href="https://github.com/ADLMedia/FerroCore/releases/latest"><img src="https://img.shields.io/github/v/release/ADLMedia/FerroCore?style=flat-square&color=0B4F8A" alt="Latest Release" /></a>
  <a href="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ADLMedia/FerroCore/ci.yml?style=flat-square&label=CI" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Tekla%20Structures-19.0%20--%202026.0-1E3A8A?style=flat-square" alt="Tekla 19.0-2026.0" />
  <img src="https://img.shields.io/badge/languages-EN%20%7C%20TR%20%7C%20DE-0E7490?style=flat-square" alt="Languages EN TR DE" />
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0F6B3A?style=flat-square" alt="Windows x64" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569?style=flat-square" alt="MIT License" /></a>
</p>

---

## Installation

1. Download **`FerroCore_Setup_vX.Y.Z.exe`** from the [**Latest Release**](https://github.com/ADLMedia/FerroCore/releases/latest) page.
2. Run the setup wizard, select your preferred language (**English**, **Türkçe**, or **Deutsch**), and click **Install** (no Python or administrator privileges required).
3. The installer automatically:
   - Installs standalone `FerroCore.exe`,
   - Detects installed **Tekla Structures** versions (`19.0` – `2026.0`) and deploys localized `.rpt` templates (`-- Proposal_List` / `-- Cutting_List` / `-- Panel_List` for EN, `-- Angebotsliste` / `-- Schnittliste` / `-- Paneelliste` for DE, `-- Teklif_Listesi` / `-- Kesim_Listesi` / `-- Panel_Listesi` for TR) and macros,
   - Registers `.tmetraj` file associations, Desktop & Start Menu shortcuts, and Windows Uninstaller entries.

---

## Tekla Workflow

```mermaid
flowchart LR
    T["Tekla Structures<br/>(19.0 – 2026.0)"] -->|"-- Cutting_List.tmetraj.rpt<br/>or FerroCore_Kesim Macro"| H["FerroCore.exe<br/>(Headless Mode)"]
    H -->|"No GUI Window"| PDF["300 DPI Vector<br/>Cutting List PDF<br/>(Model Reports folder)"]
    PDF --> VIEW["Opens PDF Automatically"]

    T -->|"-- Panel_List.tmetraj.rpt<br/>or FerroCore_Panel Macro"| P["Panel Naming Dialog<br/>(PNL* Auto-Extract)"]
    P --> PPDF["Minimalist mm<br/>Panel List PDF"]

    T -->|"-- Proposal_List.tmetraj.rpt<br/>or Live Open API"| GUI["FerroCore Studio<br/>(Estimation, Stock, Plates, Bolts, Cost)"]
    GUI --> XLS["5-Sheet Formula-Driven<br/>Excel Proposal (.xlsx)"]
    GUI --> PDF2["2D Cutting / Panel PDF"]
```

---

## Key Features

| Module | Capabilities |
| :--- | :--- |
| **Multilingual (EN / TR / DE) + Split Output Language** | Independent **Application Language** and **Report Output Language** — e.g. operate the UI in Turkish while exporting English or German PDF/Excel deliverables. Switching language in Settings also updates Tekla `.rpt` filenames automatically. |
| **EN / DIN / BS / AISC Steel Norms** | Built-in geometry catalog and bar-length rules for **EN/TR** (`IPE`, `HEA/B/M`, `UPN/UPE`, `RHS/SHS/[]`, `CHS`), **DIN/DE** (`IPB`, `U100..400`, `QRO`, `RRW`, `RO/ROR`, `RD`, `BLECH`), **BS/UK** (`UB`, `UC`, `PFC`, `RSA/EA/UA`), and **AISC/US** (`W`, `WT`, `MC`, `HSS`, `PIPE`). |
| **Direct Headless Cutting List PDF** | Triggering `-- Cutting_List` inside Tekla runs silently with no GUI window — generates a **300 DPI low-ink A4 vector PDF** in the model's `Reports` folder and opens it immediately. |
| **Project File (`.ferro`)** | One file with part list, stock, bar lengths, prices, removed profiles and rules. Saves itself, opens on any PC with FerroCore (no Tekla needed), and keeps your entries when a new report arrives. |
| **2D CAD Cutting Drawings** | 1:1 synchronized cross-sections (`SECTION A-A`) with outer section dimensions (`H`, `B`, `Ø`), complete orientation labels (`TOP`/`BOT`/`BACK`/`OPEN`), Tekla-style `┌────►` section marks, crimson setback dimensions (`Δ` mm), and automatic **90° dual-axis compound cut** cards. |
| **Panel List PDF (`PNL*`)** | Automatically extracts `PNL*` profiles from Tekla, opens a compact rename dialog (remembering previous supplier names in SQLite), and produces a clean millimeter-only A4 PDF with grouped totals. |
| **Company Branding & Settings** | Configure Company Name, Contact Info, Authorized Signatory, Logo, and Signature in Settings (`%LOCALAPPDATA%\FerroCore\branding\`). Cutting List headers stay minimal (Company Name only), while Proposal Excel and Panel PDF include full details. |
| **Steel Estimation & Stock Deduction** | Net project weight vs. commercial-bar gross order weight, live warehouse stock deduction, plate aggregation (`PL`/`BL`/`BLL`/`BLECH`/`PLATE`), anchor rods (`D`/`ROD`/`RD`), and modeled nuts (`Nut_m*`/`Mutter_m*`). |
| **About & GitHub Update Checker** | Built-in **About & Updates** page displaying version, active norms/languages, SQLite diagnostics, and non-blocking GitHub Release update checking. |

---

## UI & 2D CAD Cutting List Previews

### FerroCore Studio — Estimation, Stock Deduction & Commercial Order Workspace
![FerroCore Studio UI](docs/images/en/studio-ui-preview.png)

### Single-Axis Angled Cutting Card (`RHS100*100*5` — TOP VIEW & SECTION A-A)
![Single-Axis 2D CAD Cutting Card](docs/images/en/cutting-card-single.png)

### 90° Rotated Dual-Axis Compound Cutting Card (`UPN160` — SIDE + TOP VIEW & SECTIONS A-A / B-B)
![Dual-Axis 90-Degree Compound 2D CAD Cutting Card](docs/images/en/cutting-card-compound.png)

---

## Tekla 3D Cut-Angle Verification

All cut directions and asymmetric profile chiralities are verified against live **Tekla 2025 & 2026 3D solid vertex coordinates** ([docs/TEKLA_ANGLES_SPEC.md](docs/TEKLA_ANGLES_SPEC.md)):

| Tekla Attribute | View | Cut Section Dimension | Top / Bottom Edge Orientation (Right-Hand `X × Y = Z`) | Setback (`Δ`) |
| :--- | :--- | :--- | :--- | :--- |
| `END1/2_ANGLE_Z` | **SIDE VIEW (Web)** | `H` (Height) | `+Y (TOP)` up, `-Y (BOTTOM)` down | `Δ = H · tan(\|α\|)` |
| `END1/2_ANGLE_Y` | **TOP VIEW (Flange)** | `B` (Width) | `-Z (BACK)` up, `+Z (OPEN)` down | `Δ = B · tan(\|α\|)` |

---

## Documentation
- [**User Guide**](docs/USER_GUIDE.md) — Installation, Tekla workflow, stock deduction, and shop-floor cutting sheet reading guide.
- [**Architecture & Database**](docs/ARCHITECTURE.md) — Package layout, `.tmetraj` protocol, SQLite schema, and extensibility.
- [**Tekla 3D Angle & Chirality Spec**](docs/TEKLA_ANGLES_SPEC.md) — Shop-safety sign conventions and projection proofs.
- [**Release Process**](docs/RELEASE_PROCESS.md) — Automated tag-based CI/CD release pipeline and local build instructions.
- [**Changelog**](docs/CHANGELOG.md) | [**Third-Party Licenses**](docs/THIRD_PARTY_LICENSES.md) | [**Security Policy**](.github/SECURITY.md) | [**Contributing Guide**](.github/CONTRIBUTING.md)

---

## Developer Setup & Build

```powershell
git clone https://github.com/ADLMedia/FerroCore.git
cd FerroCore
pip install -r requirements-dev.txt

# Run unit, SQLite DB, headless PDF, and UI tests
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
python -m unittest discover -s tests -v

# Launch from source
python run.py

# Build standalone FerroCore.exe + FerroCore_Setup_vX.Y.Z.exe + SHA256SUMS.txt
powershell -ExecutionPolicy Bypass -File .\installer\build_release.ps1
```

## License
Licensed under the **MIT License** — see [LICENSE](LICENSE) and [docs/THIRD_PARTY_LICENSES.md](docs/THIRD_PARTY_LICENSES.md).

---

## ADLMedia Tekla Tools
- [**TeklaDowngrader**](https://github.com/ADLMedia/TeklaDowngrader) — Windows desktop tool that converts newer Tekla Structures models (2016–2026+) to Tekla Structures 19.0 format.
- [**Lyta**](https://github.com/ADLMedia/Lyta) — Converts Tekla NC files for ProNest or DXF-based nesting software.
- **[TeklaSteelStair](https://github.com/ADLMedia/TeklaSteelStair)** — Parametric steel stair & railing plugin suite (SteelStair & SteelStairPro) for Tekla Structures (19.0-2026+).
