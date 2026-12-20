# FerroCore Release Process

Follow this checklist whenever publishing a new version (`vX.Y.Z`) to `ADLMedia/FerroCore`.

## 1. Bump Version Numbers
Update the version string consistently in:
- `src/ferrocore/__init__.py` (`__version__`)
- `pyproject.toml` (`version`)
- `installer/FerroCoreSetup.cs` (`AppVersion`)
- `installer/ferrocore.iss` (`MyAppVersion`)
- `CHANGELOG.md` (move `[Unreleased]` items under `[X.Y.Z] - YYYY-MM-DD`)

## 2. Build & Verify Release Locally
Run the 1-command release pipeline from the repository root:
```powershell
.\installer\build_release.ps1
```
This script:
1. Runs the full test suite (`python -m unittest discover -s tests -v`).
2. Builds `dist\FerroCore\FerroCore.exe` via PyInstaller with the embedded multi-resolution icon.
3. Packages `release\FerroCore_Setup_vX.Y.Z.exe` (via Inno Setup if installed, otherwise via the native `.NET Framework 4.8` WinForms Setup Wizard).

## 3. Smoke-Test the Compiled Installer & Headless PDF Mode
```powershell
.\release\FerroCore_Setup_vX.Y.Z.exe /S
& "$env:LOCALAPPDATA\Programs\FerroCore\FerroCore.exe" --version
```

## 4. Tag, Push & Publish GitHub Release
```powershell
git add -A
git commit -m "chore(release): prepare vX.Y.Z"
git tag -a vX.Y.Z -m "FerroCore vX.Y.Z"
git push origin main --follow-tags

# Compute SHA-256 and upload Setup.exe to GitHub Releases
(Get-FileHash ".\release\FerroCore_Setup_vX.Y.Z.exe" -Algorithm SHA256).Hash
gh release create vX.Y.Z ".\release\FerroCore_Setup_vX.Y.Z.exe#FerroCore_Setup_vX.Y.Z.exe" --title "FerroCore vX.Y.Z" --notes-file release_notes.md
```
