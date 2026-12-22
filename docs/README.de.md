<p align="center">
  <a href="../README.md">English</a> | <a href="README.tr.md">Türkçe</a> | <strong>Deutsch</strong>
</p>

<p align="center">
  <img src="../assets/ferrocore.png" alt="FerroCore Logo" width="110" />
</p>

<h1 align="center">FerroCore</h1>

<p align="center">
  <strong>Stahlmassenermittlung, Lagerabzug, 2D-CAD-Schnittliste & Paneelliste für Tekla Structures (19.0 – 2026.0)</strong>
</p>

<p align="center">
  <a href="https://github.com/ADLMedia/FerroCore/releases/latest"><img src="https://img.shields.io/github/v/release/ADLMedia/FerroCore?style=flat-square&color=0B4F8A" alt="Latest Release" /></a>
  <a href="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ADLMedia/FerroCore/ci.yml?style=flat-square&label=CI" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Tekla%20Structures-19.0%20--%202026.0-1E3A8A?style=flat-square" alt="Tekla 19.0-2026.0" />
  <img src="https://img.shields.io/badge/Sprachen-DE%20%7C%20EN%20%7C%20TR-0E7490?style=flat-square" alt="Sprachen DE EN TR" />
  <img src="https://img.shields.io/badge/Plattform-Windows%2010%2F11%20x64-0F6B3A?style=flat-square" alt="Windows x64" />
  <a href="../LICENSE"><img src="https://img.shields.io/badge/Lizenz-MIT-475569?style=flat-square" alt="MIT License" /></a>
</p>

---

## Installation

1. Laden Sie **`FerroCore_Setup_vX.Y.Z.exe`** von der Seite [**Releases**](https://github.com/ADLMedia/FerroCore/releases/latest) herunter.
2. Starten Sie den Installationsassistenten, wählen Sie **Deutsch** (oder **English** / **Türkçe**) und klicken Sie auf **Installieren** (kein Python und keine Administratorrechte erforderlich).
3. Der Assistent richtet automatisch ein:
   - Eigenständige `FerroCore.exe`-Anwendung,
   - Automatische Erkennung aller installierten **Tekla Structures**-Versionen (`19.0` – `2026.0`) mit deutschen `.rpt`-Vorlagen (`-- Angebotsliste`, `-- Schnittliste`, `-- Paneelliste`) und Makros,
   - `.tmetraj`-Dateizuordnung, Desktop- & Startmenü-Verknüpfungen sowie Windows-Deinstallation.

---

## Hauptfunktionen

- **Mehrsprachig (`DE` / `EN` / `TR`) & getrennte Berichtssprache:** Programmsprache und Ausgabe-/Berichtssprache lassen sich unabhängig wählen. Ein Sprachwechsel in den Einstellungen aktualisiert auch die Tekla-`.rpt`-Vorlagen automatisch.
- **DIN / EN / BS / AISC Stahlnormen:** Integrierter Profilkatalog für **DIN/EN** (`IPE`, `HEA/HEB/HEM`, `IPB/IPBl/IPBv`, `UPN/UPE`, `U100..400`, `QRO`, `RRW`, `RO/ROR`, `L`, `T`, `RD`, `BLECH`), **BS/UK** (`UB`, `UC`, `PFC`, `RSA`) und **AISC/US** (`W`, `WT`, `MC`, `HSS`, `PIPE`).
- **Projektdatei (`.ferro`):** Teileliste, Lager, Stangenlängen, Preise und Regeln in einer Datei; speichert automatisch und lässt sich ohne Tekla weitergeben.
- **Direkte 2D-CAD-Schnittliste (PDF):** Startet im Hintergrund ohne Fenster, erzeugt 300-DPI-A4-Vektor-PDF mit maßstabsgetreuen Schnitten (`SCHNITT A-A`), Außenmaßen (`H`, `B`, `Ø`), Orientierungsmarken (`OBEN`/`UNTEN`/`RÜCKEN`/`OFFEN`) und **90°-Doppelwinkel-Karten**.
- **Paneelliste (PDF für `PNL*`-Profile):** Erkennt `PNL*`-Profile automatisch, ermöglicht eine schnelle Umbenennung im Dialog und erstellt eine übersichtliche mm-Paneelliste.
- **Firmendaten, Logo & Signatur:** Zentral unter *Einstellungen* konfigurierbar (`%LOCALAPPDATA%\FerroCore\branding\`).
- **Info & GitHub-Updateprüfung:** Integrierte Versions- und Updateprüfung über GitHub Releases.

---

## Vorschau

![FerroCore Studio](images/studio-ui-preview.png)
![2D CAD Schnittkarte](images/cutting-card-compound.png)

---

## Lizenz
Lizenziert unter der **MIT-Lizenz** — siehe [LICENSE](../LICENSE) und [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

---

## ADLMedia Tekla-Werkzeuge
- [**TeklaDowngrader**](https://github.com/ADLMedia/TeklaDowngrader) — Konvertiert neuere Tekla Structures-Modelle (2016–2026+) in das Tekla Structures 19.0-Format.
- [**Lyta**](https://github.com/ADLMedia/Lyta) — Konvertiert Tekla-NC-Dateien für ProNest und DXF-basierte Nesting-Software.
- **[TeklaSteelStair](https://github.com/ADLMedia/TeklaSteelStair)** — Parametrische Stahltreppen- und Geländer-Plugin-Suite (SteelStair & SteelStairPro) für Tekla Structures (19.0-2026+).
