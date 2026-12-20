# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.x` | Yes |

## Security & Privacy Model
FerroCore is designed as an **offline-first, local-only engineering application**:
- **Zero Telemetry:** FerroCore does not collect analytics, crash reports, or project data, and makes no outbound network requests at runtime.
- **Read-Only Tekla Integration:** `TeklaBridge.exe` reads part, bolt, and coordinate-system metadata from open Tekla Structures sessions strictly in read-only mode; it never modifies your `.db1` model.
- **Local Data Storage:** All settings, rules, and export history are stored locally in `%LOCALAPPDATA%\FerroCore\ferrocore.db`.
- **Installer Integrity:** Every official GitHub Release includes the SHA-256 checksum of `FerroCore_Setup_vX.Y.Z.exe`.

## Reporting a Vulnerability
If you discover a security vulnerability (for example in `.tmetraj` parsing, installer privileges, or Excel/PDF export handling):
1. Please **do not** open a public issue with exploit details.
2. Use GitHub's **Private Vulnerability Reporting** ("Security" tab → "Report a vulnerability") on [`ADLMedia/FerroCore`](https://github.com/ADLMedia/FerroCore/security).
3. Include steps to reproduce and affected FerroCore / Tekla version. We aim to respond within 72 hours.
