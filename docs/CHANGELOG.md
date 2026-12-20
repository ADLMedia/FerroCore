# Changelog

Bu dosya **FerroCore** projesindeki tüm önemli değişiklikleri [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) standartlarına uygun olarak belgeler.

## [1.0.0] - 2026-12-20

### Eklenenler (Added)
- **FerroCore v1.0.0 Modüler Mimari:** `src/ferrocore/{core,data,cad,exporters,tekla,ui}` katmanlı paket yapısı, `pyproject.toml` ve GitHub Actions CI (`.github/workflows/ci.yml`).
- **Direkt Arka Plan (Headless) Kesim Föyü PDF Modu:** Tekla'dan `-- Kesim_Listesi.tmetraj.rpt` veya `FerroCore_Kesim` makrosu tetiklendiğinde program arayüzü açılmadan doğrudan modelin `Reports` klasörüne 300 DPI vektörel PDF üretimi ve otomatik açılış.
- **2D CAD Kesim Çizim Motoru (`cad/cutting_drawing.py`):**
  - Canlı Tekla 2025 & 2026 3D solid doğrulamalı `YAN GÖRÜNÜŞ` (`END1/2_ANGLE_Z`) ve sağ-el kiralite doğrulamalı `ÜST GÖRÜNÜŞ` (`END1/2_ANGLE_Y`).
  - Parça ile **1:1 aynı ölçekte ve kenar kenara hizalı** kesitler (`KESİT A-A`, `KESİT B-B`), Tekla/CAD tarzı `┌────►` / `└────►` kesit işaretleri.
  - 90° çevrilerek iki eksende kesilmesi gereken parçalar için çift görünümlü (`1. KESİM — YAN` + `2. KESİM 90° ÇEVİR — ÜST`) 124 mm kartlar.
  - Yazdırılabilir, mürekkep tasarruflu renk kodlaması: Kırmızı açı/geri çekme (`Δ` mm), Mavi `TAM BOY`, Yeşil çerçeveli `ADET` kutusu.
- **Kesim Listesi İyileştirmeleri:**
  - Referans `-- KesimListesi.rpt` sütun sırası (`Poz | Adet | Profil | Uzunluk (mm) | Açı / Kesim | Ağırlık (kg) | ✓`).
  - Tekla numaralandırma toleransından kaynaklanan alt-milimetre (0.01–0.61 mm) farklarla aynı pozun ikiye bölünmesini önleyen akıllı birleştirme.
  - Hem tabloda hem 2D kesim kartlarında doğal sayısal artan poz sıralaması (`P\1, P\2, ..., P\10, P\105`).
- **Çelik Metraj, Stok Düşümü & Excel Teklif Motoru:**
  - Profil, aşık, plaka (`PL`, `BL`, `BLL`), gijon (`D16`/`D20` — kesim adet + 1m boy) ve modellenmiş somun (`Nut_m*`) hesaplamaları.
  - Proje Net (kg) ve Sipariş Brüt (kg) ağırlık ayrımı, 5 sayfalı dinamik formüllü OOXML Excel ihracı ve tek tıkla otomatik açılış.
  - Tüm 7 veri sekmesinde sağ tarafta canlı düzenleme ve detay panelleri.
- **Çoklu Tekla Sürüm Desteği (`19.0`, `2023.0`, `2025.0`, `2026.0`):**
  - C# Open API köprüleri (`bridges/*/TeklaBridge.exe`) ile çoklu oturum keşfi ve `Seçili Elemanlar` / `Tüm Model` veri çekimi.
  - Otomatik Tekla entegratörü (`FerroCore.exe --install-tekla`) ile sürüm uyumlu `.rpt` (`v3.21` / `v5.2`), yol-bağımsız makrolar ve `.tmetraj` dosya ilişkilendirmesi.
- **Sürüm Kontrollü SQLite Veritabanı (`data/database.py`):** `%LOCALAPPDATA%\FerroCore\ferrocore.db` üzerinde `schema_migrations` (`v1`), `app_settings`, `warehouse_stock`, `recent_projects`, `export_history` ve `custom_profiles` tabloları.
- **Tek Tık Windows Kurulum Sihirbazı (`FerroCore_Setup_v1.0.0.exe`):** PyInstaller standalone `FerroCore.exe` (7 çözünürlüklü gömülü Win32 ikonu) + bağımlılıksız Windows GUI kurulum/kaldırma paketi (`installer/FerroCoreSetup.cs` & `installer/ferrocore.iss`).

[1.0.0]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.0.0
