# Changelog

Bu dosya **FerroCore** projesindeki tüm önemli değişiklikleri [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) standartlarına uygun olarak belgeler.

## [1.3.0] - 2026-12-22

### Eklenenler (Added)
- **Proje dosyası (`.ferro`):** Parça listesi, stoklar, boy seçimleri, fiyatlar, projeden çıkarılan profiller, panel isimleri ve hesap kuralları tek dosyada saklanır. Dosyayı alan kişi teklifi Tekla'ya veya modele ihtiyaç duymadan aynı haliyle açar.
  - Değişiklikler kendiliğinden kaydedilir. Dosya başka bir bilgisayarda değiştiyse üzerine yazılmadan önce sorulur.
  - Tekla'dan yeni rapor alındığında modelin proje dosyası bulunur; istenirse yalnızca parça listesi yenilenir, stok ve fiyatlar kalır. Eşleşme model klasörüne göre yapılır, `Title2` yazımına bağlı değildir.
  - **Listeyi Güncelle** ile girilenler yeni revizyona taşınır; eski revizyonun dosyası değişmez.
  - **Fiyatsız Kopya** dışarıyla paylaşmak içindir. Dosyada bilgisayar yolları ve şirket bilgileri yer almaz.

### Düzeltmeler (Fixed)
- Program açıkken başka bir proje yüklendiğinde önceki projenin stok, fiyat ve boy ayarları yeni projeye taşınıyordu.
- Projeden çıkarılan profiller, filtre değiştirildiğinde veya temizlendiğinde geri geliyordu.

## [1.2.3] - 2026-12-22

### Düzeltmeler (Fixed)
- **Plaka maliyeti:** Kalınlık bazında birim fiyat girildiğinde genel plaka stoğu artık tutardan düşülür. Fiyatı girilmeyen kalınlıklar sıfır yerine genel plaka fiyatıyla hesaplanır.
- **Excel maliyet tablosu:** Plaka satırı kalınlık fiyatlarının ortalamasını kullanır; dosya Excel'de açıldığında tutar programdakiyle aynı kalır.

## [1.2.2] - 2026-12-22

### İyileştirmeler (Changed)
- **EN/DE Çoklu Dil & Önizleme Cilaları:**
  - `cutting_drawing.py` üzerinde üst ölçü çizgisindeki `(TAM BOY)` ve kesit altı kalınlık notu (`tw/tf`) EN/DE dillerine bağlandı.
  - `main_window.py` ana metraj KPI kartları, tablo başlıkları ve satır çıkarma (`✕`) düğmesi dil değişimine tam uyumlu hale getirildi.
  - İngilizce `README.md` için yerel İngilizce arayüz ve 2D CAD önizleme görselleri (`docs/images/en/`) eklendi.

## [1.2.1] - 2026-12-22

### İyileştirmeler (Changed)
- **Temiz Başlangıç:** Uygulama doğrudan açıldığında otomatik demo proje yüklemesi kaldırıldı; boş ve temiz çalışma ekranı ile başlar.
- **Metrajdan Tek Tıkla Profil Silme / Çıkarma:** Metraj Özeti tablosunda her profil satırının yanına `✕` çıkarma düğmesi (ve sağ panelde `Projeden Çıkar (Sil)` + filtre çubuğunda `Silinenleri Geri Al`) eklendi — istenmeyen beton bloklar veya geçici elemanlar projeden tek tıkla çıkarılabilir.
- **Çift Yönlü `PNL*` Panel İsim Senkronizasyonu:** Panel Listesi diyaloğunda verilen isimler Metraj Özeti / Stok / Excel'e otomatik yansır; Metraj Özeti sağ panelinde `PNL*` profili seçildiğinde yapılan isim düzenlemeleri de SQLite üzerinden Panel Listesi PDF diyaloğuyla anında senkronlanır.

## [1.2.0] - 2026-12-22

### Eklenenler (Added)
- **Tam 3 Dilli Destek (`TR` / `EN` / `DE`) & Bağımsız Rapor Dili (`i18n.py`):**
  - Uygulama arayüz dili (`ui_lang`) ve dışa aktarılan PDF/Excel rapor dili (`report_lang`) bağımsız olarak seçilebilir (ör. uygulamayı Türkçe kullanıp İngilizce veya Almanca rapor/kesim listesi üretme).
  - Kurulum sihirbazına (`FerroCore_Setup_v1.2.0.exe`) `Türkçe / English / Deutsch` dil seçimi eklendi.
  - Seçilen dile göre Tekla `.rpt` şablon isimleri otomatik oluşur ve eski dil şablonları temizlenir:
    - **TR:** `-- Teklif_Listesi.tmetraj.rpt`, `-- Kesim_Listesi.tmetraj.rpt`, `-- Panel_Listesi.tmetraj.rpt`
    - **EN:** `-- Proposal_List.tmetraj.rpt`, `-- Cutting_List.tmetraj.rpt`, `-- Panel_List.tmetraj.rpt`
    - **DE:** `-- Angebotsliste.tmetraj.rpt`, `-- Schnittliste.tmetraj.rpt`, `-- Paneelliste.tmetraj.rpt`
- **Uluslararası Çelik Profil Normları (EN / DIN / BS / AISC):**
  - Alman DIN (`IPB`, `IPBl`, `IPBv`, `U100..400`, `QRO`, `RRW`, `RO`/`ROR`, `RD`, `BLECH`, `MUTTER_M`) ve İngiliz/Amerikan BS/AISC (`UB`, `UC`, `PFC`, `W`, `WT`, `MC`, `HSS`, `PIPE`, `RSA`/`EA`/`UA`, `PLATE`) profilleri kataloğa ve sınıflandırmaya eklendi.
  - Ayarlar sekmesine `EN / TR`, `DIN / DE`, `BS / UK`, `AISC / US` norm seçimi eklendi.
- **FerroCore Markalama, Logo & Hakkında / Güncelleme Sayfası (`core/updater.py`):**
  - Yan menüde eski uygulama adı kaldırıldı; resmi `FerroCore` logosu ve sürüm bilgisi eklendi.
  - Yeni **Hakkında & Güncelleme** sekmesi ve GitHub Releases üzerinden arka planda sürüm kontrolü (`Güncellemeleri Denetle` + tek tıkla indirme) eklendi.
- **Üç Dilli Dokümantasyon:** `README.md` (EN), `docs/README.tr.md` (TR) ve `docs/README.de.md` (DE) güncellendi.

## [1.1.1] - 2026-12-21

### İyileştirmeler (Changed)
- **2D CAD Kesim Çizimleri — Tüm Profillerde Yön Etiketleri & Kesit Dış Ölçüleri (`cad/cutting_drawing.py`):**
  - Tüm profil ailelerinde (`IPE`, `HEA/HEB/HEM`, `UPN/UPE`, `L`, `T`, `RHS/SHS/[]`, `CHS/Boru`, `CC`) kesit ve görünüş kenarlarına eksiksiz `ÜST` / `ALT` / `ÜST BAŞLIK` / `ALT BAŞLIK` / `SIRT` / `AĞIZ` yön etiketleri eklendi.
  - Her kesitin dış ölçüsü (dikey `H`, yatay `B`, boru/yuvarlak kesitlerde `Ø`) teknik resim oklarıyla çakışmadan gösteriliyor.
- **README Önizleme Görselleri:** Yeni kesit dış ölçüleri ve yön etiketleriyle `docs/images/cutting-card-single.png` ve `docs/images/cutting-card-compound.png` güncellendi.

## [1.1.0] - 2026-12-20

### Eklenenler (Added)
- **Panel Listesi PDF (`PNL*` İş Akışı):**
  - Tekla Structures (19.0 – 2026.0) için `-- Panel_Listesi.tmetraj.rpt` (`v19` + modern) rapor şablonları ve `FerroCore_Panel.cs` makrosu.
  - Rapor tetiklendiğinde ana pencere açılmadan yalnızca kompakt **Panel İsimlendirme Diyaloğu (`PanelRenameDialog`)** açılır; modeldeki `PNL*` profillerini otomatik çeker, panelciye gidecek yeni isimleri sorar ve SQLite'da hatırlar.
  - Yalın, milimetre (`mm`) bazlı, sıra no'suz ve logosuz A4 PDF çıktısı (`Adet | Uzunluk (mm) | Toplam Uzunluk (mm)` + grup `TOPLAM` ve `GENEL TOPLAM`).
- **Şirket Bilgileri, Logo & İmza Yönetimi (`Ayarlar` + SQLite):**
  - `Ayarlar` sayfasından Şirket Adı, Adres, Telefon, E-posta, Web, Vergi Bilgisi, Yetkili Adı/Ünvanı, Logo ve İmza/Kaşe görsellerini tanımlama ve `%LOCALAPPDATA%\FerroCore\branding\` altında kalıcı saklama.
  - **Teklif Listesi (Excel):** Üst başlıkta şirket adı ve iletişim satırı, alt kısımda Şirket & Yetkili bloğu.
  - **Kesim Listesi (PDF):** Sade başlık formatı — yalnızca `<Şirket Adı> — KESİM LİSTESİ`.
  - **Panel Listesi (PDF):** Şirket adı/iletişim başlığı ve tanımlıysa yetkili/imza bloğu.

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

[1.3.0]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.3.0
[1.2.3]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.2.3
[1.2.2]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.2.2
[1.2.1]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.2.1
[1.2.0]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.2.0
[1.1.1]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.1.1
[1.1.0]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.1.0
[1.0.0]: https://github.com/ADLMedia/FerroCore/releases/tag/v1.0.0
