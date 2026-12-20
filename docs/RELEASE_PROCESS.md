# FerroCore Release Process

Follow this checklist whenever publishing a new version (`vX.Y.Z`) to `ADLMedia/FerroCore`.

## 1. Bump Version Numbers
Update the version string consistently in:
- `src/ferrocore/__init__.py` (`__version__`)
- `pyproject.toml` (`version`)
- `installer/FerroCoreSetup.cs` (`AppVersion`)
- `installer/ferrocore.iss` (`MyAppVersion` fallback)
- `docs/CHANGELOG.md` (move `[Unreleased]` items under `[X.Y.Z] - YYYY-MM-DD`)

## 2. Automated CI/CD Release (Recommended)
Pushing a `vX.Y.Z` tag triggers [`.github/workflows/release.yml`](../.github/workflows/release.yml) on `windows-latest`:
1. Validates that the `vX.Y.Z` tag matches `src/ferrocore/__init__.py` and `pyproject.toml`.
2. Runs the isolated `unittest` suite (`QT_QPA_PLATFORM=offscreen`, no local Tekla installation required).
3. Executes `.\installer\build_release.ps1 -Version X.Y.Z -SkipTests -InstallerType Native` to build `dist\FerroCore\FerroCore.exe`, `release\FerroCore_Setup_vX.Y.Z.exe`, and `release\SHA256SUMS.txt`.
4. Smoke-tests `dist\FerroCore\FerroCore.exe --version`.
5. Uploads workflow artifacts and creates/updates the GitHub Release `vX.Y.Z` with `FerroCore_Setup_vX.Y.Z.exe` and `SHA256SUMS.txt`.

```powershell
git add -A
git commit -m "chore(release): prepare vX.Y.Z"
git tag -a vX.Y.Z -m "FerroCore vX.Y.Z"
git push origin main --follow-tags
```

You can also run a dry-run build without publishing a GitHub Release via **Actions → Release — Build & Publish Windows Installer → Run workflow**.

## 3. Local Build & Smoke-Test (Optional)
Run the 1-command release pipeline locally from the repository root:
```powershell
.\installer\build_release.ps1
```
This script automatically reads `__version__` from `src/ferrocore/__init__.py`, runs the test suite, builds `dist\FerroCore\FerroCore.exe`, packages `release\FerroCore_Setup_vX.Y.Z.exe`, and generates `release\SHA256SUMS.txt`.

```powershell
.\release\FerroCore_Setup_vX.Y.Z.exe /S
& "$env:LOCALAPPDATA\Programs\FerroCore\FerroCore.exe" --version
```
