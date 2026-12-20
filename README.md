<p align="center">
  <strong>English</strong> | <a href="docs/README.tr.md">Türkçe</a>
</p>

<p align="center">
  <img src="assets/ferrocore.png" alt="FerroCore Logo" width="110" />
</p>

<h1 align="center">FerroCore</h1>

<p align="center">
  <strong>Structural Steel Estimation, Stock Deduction & 2D CAD Cutting Sheet Suite for Tekla Structures (19.0 – 2026.0)</strong>
</p>

<p align="center">
  <a href="https://github.com/ADLMedia/FerroCore/releases/latest"><img src="https://img.shields.io/github/v/release/ADLMedia/FerroCore?style=flat-square&color=0B4F8A" alt="Latest Release" /></a>
  <a href="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml"><img src="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Tekla%20Structures-19.0%20--%202026.0-1E3A8A?style=flat-square" alt="Tekla 19.0-2026.0" />
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0F6B3A?style=flat-square" alt="Windows x64" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569?style=flat-square" alt="MIT License" /></a>
</p>

---

## One-Click Installer for Engineers (No Python Required)

A standalone, zero-dependency Windows installer is ready for structural engineers — no Python or third-party libraries needed:

1. Download **`FerroCore_Setup_vX.Y.Z.exe`** from the [**Latest Release**](https://github.com/ADLMedia/FerroCore/releases/latest) page.
2. Double-click and press **"Kurulumu Başlat"** (no administrator privileges required).
3. The setup wizard automatically:
   - Installs the standalone `FerroCore.exe` desktop application,
   - Detects all installed **Tekla Structures** versions (`19.0`, `2023.0`, `2025.0`, `2026.0`) and deploys `.rpt` templates (`-- Teklif_Listesi`, `-- Kesim_Listesi`) and macros (`FerroCore_Teklif`, `FerroCore_Kesim`),
   - Registers `.tmetraj` file associations, Desktop & Start Menu shortcuts, and Windows Uninstaller entries.

---

## Tekla Workflow

```mermaid
flowchart LR
    T["Tekla Structures<br/>(19.0 – 2026.0)"] -->|"-- Kesim_Listesi.tmetraj.rpt<br/>or FerroCore_Kesim Macro"| H["FerroCore.exe<br/>(Headless Mode)"]
    H -->|"No GUI Window"| PDF["300 DPI Vector<br/>Cutting Sheet PDF<br/>(Model Reports folder)"]
    PDF --> VIEW["Opens PDF Automatically"]

    T -->|"-- Teklif_Listesi.tmetraj.rpt<br/>or Live Open API"| GUI["FerroCore Studio<br/>(Estimation, Stock, Plates, Bolts, Cost)"]
    GUI --> XLS["5-Sheet Formula-Driven<br/>Excel Estimation (.xlsx)"]
    GUI --> PDF2["2D Cutting Sheet PDF"]
```

---

## Key Features

| Module | Capabilities |
| :--- | :--- |
| **Direct Headless Cutting Sheet PDF** | Triggering `-- Kesim_Listesi` inside Tekla runs silently with no GUI window — generates a **300 DPI low-ink A4 vector PDF** directly in the model's `Reports` folder and opens it immediately. |
| **2D CAD Cutting Drawings** | Generates 1:1 synchronized cross-sections (`KESİT A-A`) strictly for angled parts, Tekla-style `┌────►` section marks, crimson chalk-marking setback dimensions (`Δ` mm), cobalt `TAM BOY` (full length), and forest-green `ADET` (quantity) pills. |
| **90° Dual-Axis Compound Cuts** | Parts with angled cuts in both `SIDE (Z)` and `TOP (Y)` planes automatically receive a unified two-view card: **`1. KESİM — YAN GÖRÜNÜŞ (KESİT A-A)`** + **`2. KESİM (90° ÇEVİR) — ÜST GÖRÜNÜŞ (KESİT B-B)`**. |
| **Steel Estimation & Stock Deduction** | Separates project net weight from gross order weight rounded to commercial bar lengths (6m / 12m / custom), supports live warehouse stock deduction, aggregates `PL`/`BL`/`BLL` plates, and applies configurable waste allowances. |
| **Anchor Rods (Gijon) & Modeled Nuts** | Includes `D16`/`D20` threaded rods in total project weight with both piece-cut breakdown and 1m rounded order lengths; includes `Nut_m*` modeled profiles in project weight and merges them cleanly into the fasteners table. |
| **Multi-Version Tekla Open API** | Discovers multiple concurrent Tekla sessions (`19.0`, `2023.0`, `2025.0`, `2026.0`), allows project switching, and extracts either the full model or **Selected Objects Only** (ideal for multi-building models). |
| **EN/ISO & Turkish Profile Catalog** | Built-in geometry catalog for `IPE`, `HEA`, `HEB`, `HEM`, `INP`, `UPN`, `UPE`, `RHS`/`SHS`/`P120*60*2`/`[]120*60*2` hollow sections, `CHS`/`D114.3*4` pipes, `L` angles, and `CC`/`Z` purlins. |
| **Versioned SQLite Database** | Stores persistent rules, UI theme, export history, recent projects, and future-ready warehouse & custom profile tables in `%LOCALAPPDATA%\FerroCore\ferrocore.db`. |

---

## UI & 2D CAD Cutting Sheet Previews

### FerroCore Studio — Steel Estimation, Stock Deduction & Commercial Order Workspace
![FerroCore Studio UI](docs/images/studio-ui-preview.png)

### Single-Axis Angled Cutting Card (`RHS100*100*5` — TOP VIEW & SECTION A-A)
![Single-Axis 2D CAD Cutting Card](docs/images/cutting-card-single.png)

### 90° Rotated Dual-Axis Compound Cutting Card (`UPN160` — SIDE + TOP VIEW & SECTIONS A-A / B-B)
![Dual-Axis 90-Degree Compound 2D CAD Cutting Card](docs/images/cutting-card-compound.png)

---

## Tekla 3D Cut-Angle Verification

All cut directions and asymmetric profile chiralities are verified against live **Tekla 2025 & 2026 3D solid vertex coordinates** (full derivation: [docs/TEKLA_ANGLES_SPEC.md](docs/TEKLA_ANGLES_SPEC.md)):

| Tekla Attribute | View | Cut Section Dimension | Top / Bottom Edge Orientation (Right-Hand `X × Y = Z`) | Setback (`Δ`) |
| :--- | :--- | :--- | :--- | :--- |
| `END1/2_ANGLE_Z` | **SIDE VIEW (Web)** | `H` (Height) | `+Y (TOP)` up, `-Y (BOTTOM)` down | `Δ = H · tan(\|α\|)` |
| `END1/2_ANGLE_Y` | **TOP VIEW (Flange)** | `B` (Width) | `-Z (BACK)` up, `+Z (OPEN)` down | `Δ = B · tan(\|α\|)` |

---

## Documentation
- [**User Guide (USER_GUIDE.md)**](docs/USER_GUIDE.md) — Installation, Tekla workflow, stock deduction, and shop-floor cutting sheet reading guide.
- [**Architecture & Database (ARCHITECTURE.md)**](docs/ARCHITECTURE.md) — Package layout, `.tmetraj` protocol, SQLite schema, and extensibility.
- [**Tekla 3D Angle & Chirality Spec (TEKLA_ANGLES_SPEC.md)**](docs/TEKLA_ANGLES_SPEC.md) — Shop-safety sign conventions and projection proofs.
- [**Release Process (RELEASE_PROCESS.md)**](docs/RELEASE_PROCESS.md) — Automated tag-based CI/CD release pipeline and local build instructions.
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
.\installer\build_release.ps1
```

## License
This project is licensed under the **MIT License** — see [LICENSE](LICENSE) and [docs/THIRD_PARTY_LICENSES.md](docs/THIRD_PARTY_LICENSES.md) for details.

---

## ADLMedia Tekla Tools
- [**TeklaDowngrader**](https://github.com/ADLMedia/TeklaDowngrader) — Windows desktop tool that converts newer Tekla Structures models (2016–2026+) to Tekla Structures 19.0 format.
- [**Lyta**](https://github.com/ADLMedia/Lyta) — Converts Tekla NC files for ProNest or DXF-based nesting software.
