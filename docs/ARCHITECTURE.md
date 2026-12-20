# FerroCore Architecture & Developer Guide

This document describes the internal architecture, data formats, database schema, and extension points of **FerroCore v1.0.0**.

---

## 1. Layered Package Architecture

FerroCore strictly separates pure domain logic from Qt presentation so that headless automation (`--kesim-pdf`, `--install-tekla`) and unit tests remain fast and independent of GUI state.

```mermaid
flowchart TD
    MAIN["main.py<br/>(CLI Router: Headless KESIM PDF / GUI / --install-tekla)"]
    PATHS["paths.py<br/>(PyInstaller _MEIPASS & %LOCALAPPDATA%)"]

    CORE["core/<br/>models.py • parser.py • calculator.py • profile_catalog.py"]
    DATA["data/<br/>database.py (SQLite v1) • stock_repository.py"]
    CAD["cad/<br/>cutting_drawing.py (1:1 Vector QPainter Engine)"]
    EXP["exporters/<br/>xlsx_writer.py • excel_exporter.py • pdf_cutting_sheet.py"]
    TEKLA["tekla/<br/>api_service.py • integrator.py"]
    UI["ui/<br/>main_window.py (7-Page PySide6 Studio)"]

    MAIN --> CORE
    MAIN --> DATA
    MAIN --> EXP
    MAIN --> TEKLA
    MAIN --> UI
    UI --> CORE
    UI --> DATA
    UI --> CAD
    UI --> EXP
    UI --> TEKLA
    EXP --> CORE
    EXP --> CAD
    TEKLA --> PATHS
    DATA --> PATHS
```

---

## 2. `.tmetraj` Wire Format Specification (v1)

Both the Tekla `.rpt` templates (`v3.21` for Tekla 19.0, `v5.2` for Tekla 2023–2026) and the C# Open API bridge (`bridges/src/TeklaBridge.cs`) emit the exact same UTF-8/CP1254 pipe-delimited record format:

### Header Records (`H`)
```text
H|VERSION|1
H|REPORT_MODE|TEKLIF        # or KESIM (triggers headless PDF-only mode!)
H|PROJECT_NAME|<model>
H|TITLE1|<stage / content>
H|TITLE2|<project title>
H|MODEL_PATH|<full path>
H|TEKLA_VERSION|<e.g. 2026.0>
H|SCOPE|<ALL / SELECTED>
H|DATE|<DD.MM.YYYY>
```

### Part Records (`P` — 19 payload fields + `END` sentinel)
```text
P|PROFILE|PROFILE_TYPE|MATERIAL|NAME|CLASS|PHASE|PART_POS|ASSEMBLY_POS|LENGTH|WIDTH|WEIGHT_NET|WEIGHT_GROSS|WEIGHT_M|AREA|QTY|END1_ANGLE_Y|END1_ANGLE_Z|END2_ANGLE_Y|END2_ANGLE_Z|END
```

### Fastener Records (`B`, `N`, `W`)
```text
B|DIAMETER|LENGTH|STANDARD|SITE_WORKSHOP|QTY|WEIGHT|END
N|DIAMETER|STANDARD|QTY|WEIGHT|END
W|DIAMETER|STANDARD|QTY|WEIGHT|END
```

---

## 3. Versioned SQLite Database (`ferrocore.db`)

Located at `%LOCALAPPDATA%\FerroCore\ferrocore.db` (always writable even when `FerroCore.exe` is installed under `C:\Program Files\FerroCore`). Uses `PRAGMA journal_mode=WAL` and `schema_migrations` for forward-compatible upgrades.

| Table | Purpose |
| :--- | :--- |
| `schema_migrations` | Tracks applied schema versions (`SCHEMA_VERSION = 1`). |
| `app_settings` | JSON key-value store (`dark_mode`, serialized `RuleSettings`, future flags). |
| `warehouse_stock` | Persistent item-level `stock_m`, `stock_kg`, `custom_bar_m`, `unit_price`, `notes`. |
| `recent_projects` | Recently opened `.tmetraj` files and Tekla models (`UNIQUE(file_path)`). |
| `export_history` | Audit log of every `TEKLIF_EXCEL`, `KESIM_PDF_GUI`, and `KESIM_PDF_HEADLESS` export. |
| `custom_profiles` | Extension table for user-defined profile geometry (`family, h, b, tw, tf, weight_m`). |

### Adding a Future Migration (`v2`)
1. Increment `SCHEMA_VERSION` in `src/ferrocore/data/database.py`.
2. Add `if cur < 2:` inside `FerroCoreDatabase._apply_migrations()` with idempotent DDL and `INSERT INTO schema_migrations (version, applied_at) VALUES (2, ...)`.
3. Add a migration unit test in `tests/test_suite.py`.

---

## 4. PyInstaller Frozen Path Contract (`paths.py`)
- **Read-only bundled resources** (`assets/`, `bridges/`, `tekla_integration/`, `sample_data/`) MUST be resolved via `get_resource_path(...)` (checks `sys._MEIPASS` first, then exe directory, then repo root).
- **Writable runtime files** (SQLite DB, live Tekla API temp extracts `_live_api_*.tmetraj`, logs) MUST go under `get_app_data_dir()` / `get_temp_dir()` (`%LOCALAPPDATA%\FerroCore\...`), NEVER into the install folder!

---

## 5. Planned Extension Points
The modular layout is designed to accommodate future modules cleanly without refactoring core logic:
- `src/ferrocore/nesting/` — 1D bar cutting optimization (FFD / column generation) consuming `CuttingListResult`.
- `src/ferrocore/dstv/` — DSTV / NC1 export using verified bevel geometry from `cad/cutting_drawing.py`.
- `src/ferrocore/data/` — Multi-project SQLite warehouse & ERP sync.
