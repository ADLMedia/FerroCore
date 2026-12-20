# Contributing to FerroCore

Contributions, bug reports, and steel-detailing improvement ideas are welcome!

## Development Setup
1. Clone the repository:
   ```powershell
   git clone https://github.com/ADLMedia/FerroCore.git
   cd FerroCore
   ```
2. Install Python 3.11+ (tested on Python 3.13) and dependencies:
   ```powershell
   pip install -r requirements-dev.txt
   ```
3. Run the full test suite (headless Qt mode):
   ```powershell
   $env:QT_QPA_PLATFORM = "offscreen"
   $env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
   python -m unittest discover -s tests -v
   ```
4. Launch FerroCore from source:
   ```powershell
   python run.py
   ```

## Architectural Boundaries
Keep domain logic decoupled from the Qt GUI so headless modes and unit tests stay fast and reliable:
- `src/ferrocore/core/` — Pure Python data models, `.tmetraj` parser, estimation & cutting calculator, EN/ISO profile catalog (NO Qt imports).
- `src/ferrocore/data/` — Versioned SQLite database (`database.py`) and stock repository abstractions.
- `src/ferrocore/cad/` — 2D vector cross-section and bevel drawing engine (`QPainter`). **Before touching cut-angle signs or views, read [docs/TEKLA_ANGLES_SPEC.md](../docs/TEKLA_ANGLES_SPEC.md)!**
- `src/ferrocore/exporters/` — Pure-Python OOXML Excel exporter and 300 DPI PDF Kesim Föyü exporter.
- `src/ferrocore/tekla/` — Multi-version Tekla Open API bridge service & template/macro integrator.
- `src/ferrocore/ui/` — PySide6 desktop studio UI.

## Pull Request Checklist
- [ ] All unit & headless UI tests pass (`python -m unittest discover -s tests -v`).
- [ ] Any change to cut-angle drawing is verified against [docs/TEKLA_ANGLES_SPEC.md](../docs/TEKLA_ANGLES_SPEC.md) and visually inspected in exported PDFs.
- [ ] Any SQLite schema change increments `SCHEMA_VERSION` and adds an idempotent migration in `FerroCoreDatabase._apply_migrations()`.
- [ ] `docs/CHANGELOG.md` updated under `[Unreleased]`.
