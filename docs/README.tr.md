<p align="center">
  <a href="../README.md">English</a> | <strong>Türkçe</strong> | <a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <img src="../assets/ferrocore.png" alt="FerroCore Logo" width="110" />
</p>

<h1 align="center">FerroCore</h1>

<p align="center">
  <strong>Tekla Structures (19.0 – 2026.0) için Çelik Metraj, Stok Düşümü, 2D CAD Kesim Listesi & Panel Listesi Uygulaması</strong>
</p>

<p align="center">
  <a href="https://github.com/ADLMedia/FerroCore/releases/latest"><img src="https://img.shields.io/github/v/release/ADLMedia/FerroCore?style=flat-square&color=0B4F8A" alt="Latest Release" /></a>
  <a href="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ADLMedia/FerroCore/ci.yml?style=flat-square&label=CI" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Tekla%20Structures-19.0%20--%202026.0-1E3A8A?style=flat-square" alt="Tekla 19.0-2026.0" />
  <img src="https://img.shields.io/badge/diller-TR%20%7C%20EN%20%7C%20DE-0E7490?style=flat-square" alt="Diller TR EN DE" />
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0F6B3A?style=flat-square" alt="Windows x64" />
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569?style=flat-square" alt="MIT License" /></a>
</p>

---

## Kurulum

1. [**En Güncel Sürüm (Releases)**](https://github.com/ADLMedia/FerroCore/releases/latest) sayfasından **`FerroCore_Setup_vX.Y.Z.exe`** dosyasını indirin.
2. Kurulum sihirbazını çalıştırın, dilinizi seçin (**Türkçe**, **English** veya **Deutsch**) ve **Kurulumu Başlat** butonuna basın (Python veya yönetici izni gerekmez).
3. Kurulum otomatik olarak:
   - Bağımsız `FerroCore.exe` uygulamasını kurar,
   - Kurulu tüm **Tekla Structures** sürümlerini (`19.0` – `2026.0`) tarayıp seçilen dildeki `.rpt` şablonlarını (`-- Teklif_Listesi` / `-- Kesim_Listesi` / `-- Panel_Listesi`, EN: `-- Proposal_List` / `-- Cutting_List` / `-- Panel_List`, DE: `-- Angebotsliste` / `-- Schnittliste` / `-- Paneelliste`) ve makroları yükler,
   - `.tmetraj` dosya ilişkilendirmesini, Masaüstü & Başlat Menüsü kısayollarını ve Windows Program Kaldırıcıyı oluşturur.

---

## Tekla İçinden Çalışma Akışı

```mermaid
flowchart LR
    T["Tekla Structures<br/>(19.0 – 2026.0)"] -->|"-- Kesim_Listesi.tmetraj.rpt<br/>veya FerroCore_Kesim Makrosu"| H["FerroCore.exe<br/>(Arka Plan / Headless Mod)"]
    H -->|"Pencere AÇILMAZ"| PDF["300 DPI Vektörel<br/>Kesim Listesi PDF<br/>(Model Reports klasörü)"]
    PDF --> VIEW["Otomatik PDF Açılır"]

    T -->|"-- Panel_Listesi.tmetraj.rpt<br/>veya FerroCore_Panel Makrosu"| P["Panel İsimlendirme Diyaloğu<br/>(PNL* Otomatik Çekim)"]
    P --> PPDF["Yalın mm Bazlı<br/>Panel Listesi PDF"]

    T -->|"-- Teklif_Listesi.tmetraj.rpt<br/>veya Canlı Open API"| GUI["FerroCore Stüdyo<br/>(Metraj, Stok, Plaka, Cıvata, Maliyet)"]
    GUI --> XLS["5 Sayfalı Formüllü<br/>Excel Teklif Listesi (.xlsx)"]
    GUI --> PDF2["2D Kesim / Panel PDF"]
```

---

## Temel Özellikler

| Modül | Özellikler |
| :--- | :--- |
| **Çoklu Dil (`TR` / `EN` / `DE`) & Bağımsız Rapor Dili** | Uygulama dili ile rapor/çıktı dili birbirinden bağımsız seçilebilir (ör. uygulamayı Türkçe kullanıp İngilizce veya Almanca PDF/Excel çıktısı alma). Ayarlardan dil değiştiğinde Tekla `.rpt` şablon isimleri de otomatik güncellenir. |
| **EN / DIN / BS / AISC Çelik Normları** | **EN/TR** (`IPE`, `HEA/B/M`, `UPN/UPE`, `RHS/SHS/[]`, `CHS`), **DIN/DE** (`IPB`, `U100..400`, `QRO`, `RRW`, `RO/ROR`, `RD`, `BLECH`), **BS/UK** (`UB`, `UC`, `PFC`, `RSA/EA/UA`) ve **AISC/US** (`W`, `WT`, `MC`, `HSS`, `PIPE`) profilleri için tam kesit kataloğu ve ticari boy kuralları. |
| **Direkt Kesim Listesi PDF** | Tekla'dan `-- Kesim_Listesi` tetiklendiğinde uygulama açılmaz; doğrudan modelin `Reports` klasörüne **300 DPI mürekkep tasarruflu A4 vektörel PDF** üretilir ve anında açılır. |
| **Proje Dosyası (`.ferro`)** | Parça listesi, stok, boy, fiyat, çıkarılan profiller ve kurallar tek dosyada. Kendiliğinden kaydedilir, FerroCore kurulu her bilgisayarda Tekla olmadan açılır, yeni rapor geldiğinde girilenler korunur. |
| **2D CAD Kesim Çizimleri** | 1:1 eş ölçekli kesit (`KESİT A-A`), kesit dış ölçüleri (`H`, `B`, `Ø`), tüm profillerde `ÜST`/`ALT`/`SIRT`/`AĞIZ` yön etiketleri, Tekla tarzı `┌────►` kesit işareti, kırmızı geri çekme ölçüsü (`Δ` mm) ve **90° çift eksen çevirmeli** kesim kartları. |
| **Panel Listesi PDF (`PNL*`)** | Modeldeki `PNL*` profillerini otomatik çeker, kompakt isimlendirme diyaloğunda yeni isimleri sorar (SQLite'da hatırlar) ve milimetre (`mm`) bazlı yalın A4 PDF üretir. |
| **Şirket Bilgileri, Logo & İmza** | `Ayarlar` sekmesinden şirket bilgileri, yetkili, logo ve imza tanımlanabilir. Kesim Listesi başlığında yalnızca Şirket Adı görünür; Teklif Excel ve Panel PDF'te tüm detaylar yer alır. |
| **Çelik Metraj & Stok Düşümü** | Net proje ağırlığı vs. ticari boy brüt sipariş ağırlığı, canlı stok düşümü, `PL`/`BL`/`BLL`/`BLECH` plaka toplama, gijon (`D`/`ROD`/`RD`) ve modellenmiş somun (`Nut_m*`/`Mutter_m*`) hesabı. |
| **Hakkında & Güncelleme Kontrolü** | Sürüm bilgisi, aktif dil/norm/SQLite tanılama ve GitHub Releases üzerinden arka planda sürüm güncelleme kontrolü. |

---

## Arayüz ve 2D CAD Kesim Listesi Önizlemeleri

### FerroCore Stüdyo — Profil Metraj, Stok Düşümü ve Sipariş Ekranı
![FerroCore Stüdyo Arayüzü](images/studio-ui-preview.png)

### Tek Eksenli Açılı Kesim Kartı (`RHS100*100*5` — ÜST GÖRÜNÜŞ & KESİT A-A)
![Tek Eksenli 2D CAD Kesim Kartı](images/cutting-card-single.png)

### 90° Çevirmeli Çift Eksenli Kesim Kartı (`UPN160` — YAN + ÜST GÖRÜNÜŞ & KESİT A-A / B-B)
![Çift Eksenli 90 Derece Çevirmeli 2D CAD Kesim Kartı](images/cutting-card-compound.png)

---

## Dokümantasyon
- [**Kullanıcı Kılavuzu (USER_GUIDE.md)**](USER_GUIDE.md)
- [**Mimari & Veritabanı (ARCHITECTURE.md)**](ARCHITECTURE.md)
- [**Tekla 3D Açı & Kiralite Spesifikasyonu (TEKLA_ANGLES_SPEC.md)**](TEKLA_ANGLES_SPEC.md)
- [**Sürüm & Yayın Süreci (RELEASE_PROCESS.md)**](RELEASE_PROCESS.md)
- [**Değişiklik Geçmişi (CHANGELOG.md)**](CHANGELOG.md) | [**Üçüncü Parti Lisanslar**](THIRD_PARTY_LICENSES.md) | [**Güvenlik**](../.github/SECURITY.md) | [**Katkı Rehberi**](../.github/CONTRIBUTING.md)

---

## Lisans
Bu proje **MIT Lisansı** altında lisanslanmıştır — detaylar için [LICENSE](../LICENSE) ve [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) dosyalarına bakınız.

---

## ADLMedia Tekla Araçları
- [**TeklaDowngrader**](https://github.com/ADLMedia/TeklaDowngrader) — Yeni sürüm Tekla Structures modellerini (2016–2026+) Tekla Structures 19.0 biçimine dönüştüren Windows masaüstü uygulaması.
- [**Lyta**](https://github.com/ADLMedia/Lyta) — Tekla NC dosyalarını ProNest ve DXF tabanlı nesting yazılımları için dönüştüren araç.
- **[TeklaSteelStair](https://github.com/ADLMedia/TeklaSteelStair)** — Tekla Structures (19.0-2026+) için parametrik çelik merdiven ve korkuluk eklenti paketi (SteelStair & SteelStairPro).
