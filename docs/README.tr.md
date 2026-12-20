<p align="center">
  <a href="../README.md">English</a> | <strong>Türkçe</strong>
</p>

<p align="center">
  <img src="../assets/ferrocore.png" alt="FerroCore Logo" width="110" />
</p>

<h1 align="center">FerroCore</h1>

<p align="center">
  <strong>Tekla Structures (19.0 – 2026.0) için Çelik Metraj, Stok Düşümü & 2D CAD Kesim Föyü Uygulaması</strong><br />
  <em>Structural Steel Estimation, Stock Deduction & Shop-Floor 2D Cutting Sheet Suite for Tekla Structures</em>
</p>

<p align="center">
  <a href="https://github.com/ADLMedia/FerroCore/releases/latest"><img src="https://img.shields.io/github/v/release/ADLMedia/FerroCore?style=flat-square&color=0B4F8A" alt="Latest Release" /></a>
  <a href="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml"><img src="https://github.com/ADLMedia/FerroCore/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Tekla%20Structures-19.0%20--%202026.0-1E3A8A?style=flat-square" alt="Tekla 19.0-2026.0" />
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0F6B3A?style=flat-square" alt="Windows x64" />
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569?style=flat-square" alt="MIT License" /></a>
</p>

---

## Mühendisler İçin Tek Tık Kurulum (Python Gerekmez)

Bilgisayarında Python veya herhangi bir kütüphane kurulu olmayan mühendisler için tek dosya kurulum paketi hazırdır:

1. [**En Güncel Sürüm (Releases)**](https://github.com/ADLMedia/FerroCore/releases/latest) sayfasından **`FerroCore_Setup_vX.Y.Z.exe`** dosyasını indirin.
2. Çift tıklayıp **"Kurulumu Başlat"** butonuna basın (yönetici izni gerekmez).
3. Kurulum sihirbazı otomatik olarak:
   - Bağımsız `FerroCore.exe` uygulamasını kurar,
   - Bilgisayardaki tüm **Tekla Structures** sürümlerini (`19.0`, `2023.0`, `2025.0`, `2026.0`) tarayıp `.rpt` şablonlarını (`-- Teklif_Listesi`, `-- Kesim_Listesi`) ve makroları (`FerroCore_Teklif`, `FerroCore_Kesim`) otomatik yükler,
   - `.tmetraj` dosya ilişkilendirmesini, Masaüstü & Başlat Menüsü kısayollarını ve Windows Program Kaldırıcıyı oluşturur.

---

## Tekla İçinden Çalışma Akışı

```mermaid
flowchart LR
    T["Tekla Structures<br/>(19.0 – 2026.0)"] -->|"-- Kesim_Listesi.tmetraj.rpt<br/>veya FerroCore_Kesim Makrosu"| H["FerroCore.exe<br/>(Arka Plan / Headless Mod)"]
    H -->|"Pencere AÇILMAZ"| PDF["300 DPI Vektörel<br/>Kesim Föyü PDF<br/>(Model Reports klasörü)"]
    PDF --> VIEW["Otomatik PDF Açılır"]

    T -->|"-- Teklif_Listesi.tmetraj.rpt<br/>veya Canlı Open API"| GUI["FerroCore Stüdyo<br/>(Metraj, Stok, Plaka, Cıvata, Maliyet)"]
    GUI --> XLS["5 Sayfalı Formüllü<br/>Excel Teklif Listesi (.xlsx)"]
    GUI --> PDF2["2D Kesim Föyü PDF"]
```

---

## Temel Özellikler

| Modül | Özellikler |
| :--- | :--- |
| **Direkt Kesim Föyü PDF** | Tekla'dan `-- Kesim_Listesi` tetiklendiğinde uygulama açılmaz; doğrudan modelin `Reports` klasörüne **300 DPI mürekkep tasarruflu A4 vektörel PDF** üretilir ve anında açılır. |
| **2D CAD Kesim Çizimleri** | Sadece açılı kesilen parçalar için 1:1 eş ölçekli kesit (`KESİT A-A`), Tekla tarzı `┌────►` kesit işareti, kırmızı tebeşir geri çekme ölçüsü (`Δ` mm), `TAM BOY` (mavi) ve `ADET` (yeşil) kodlaması. |
| **90° Çevirmeli (Çift Eksenli) Kesimler** | Hem `YAN (Z)` hem `ÜST (Y)` ekseninde açılı kesimi olan parçalar için tek kartta **`1. KESİM — YAN GÖRÜNÜŞ (KESİT A-A)`** + **`2. KESİM (90° ÇEVİR) — ÜST GÖRÜNÜŞ (KESİT B-B)`**. |
| **Çelik Metraj & Stok Düşümü** | Net proje ağırlığı ve ticari boya (6m / 12m / özel) yuvarlanmış brüt sipariş ağırlığı; eldeki stok düşümü; `PL`, `BL`, `BLL` plaka toplama ve ekstra fire desteği. |
| **Gijon & Modellenmiş Somun** | `D16`/`D20` gijonlar proje kg'ına dahil, hem kesim parça adedi hem 1 m yuvarlanmış sipariş boyu; `Nut_m*` profilleri proje kg'ına dahil ve bağlantı elemanları tablosunda birleşik gösterim. |
| **Çoklu Tekla Open API** | Aynı anda açık birden fazla Tekla sürümü (`19.0`, `2023.0`, `2025.0`, `2026.0`) ve oturum arasında proje seçimi; yan yana 2 binadan yalnızca **Seçili Elemanları** çekme. |
| **EN/ISO & Türk Profil Kataloğu** | `IPE`, `HEA`, `HEB`, `HEM`, `INP`, `UPN`, `UPE`, `RHS`/`SHS`/`P120*60*2`/`[]120*60*2` kutu profiller, `CHS`/`D114.3*4` borular, `L` köşebentler, `CC`/`Z` aşıklar. |
| **Sürüm Kontrollü SQLite DB** | `%LOCALAPPDATA%\FerroCore\ferrocore.db` üzerinde kalıcı kurallar, tema, çıktı geçmişi, son projeler ve geleceğe dönük depo & özel profil tabloları. |

---

## Arayüz ve 2D CAD Kesim Föyü Önizlemeleri

### FerroCore Stüdyo — Profil Metraj, Stok Düşümü ve Sipariş Ekranı
![FerroCore Stüdyo Arayüzü](images/studio-ui-preview.png)

### Tek Eksenli Açılı Kesim Kartı (`RHS100*100*5` — ÜST GÖRÜNÜŞ & KESİT A-A)
![Tek Eksenli 2D CAD Kesim Kartı](images/cutting-card-single.png)

### 90° Çevirmeli Çift Eksenli Kesim Kartı (`UPN160` — YAN + ÜST GÖRÜNÜŞ & KESİT A-A / B-B)
![Çift Eksenli 90 Derece Çevirmeli 2D CAD Kesim Kartı](images/cutting-card-compound.png)

---

## Tekla 3D Kesim Açısı Doğrulaması

Tüm kesim yönleri ve asimetrik profil kiralitesi canlı **Tekla 2025 & 2026 3D solid köşe koordinatları** üzerinde doğrulanmıştır (detaylı ispat: [docs/TEKLA_ANGLES_SPEC.md](TEKLA_ANGLES_SPEC.md)):

| Tekla Niteliği | Görünüş | Kesilen Kesit Boyutu | Üst / Alt Kenar Yönü (Sağ-El `X × Y = Z`) | Geri Çekme (`Δ`) |
| :--- | :--- | :--- | :--- | :--- |
| `END1/2_ANGLE_Z` | **YAN GÖRÜNÜŞ (Gövde)** | `H` (Yükseklik) | `+Y (ÜST)` yukarı, `-Y (ALT)` aşağı | `Δ = H · tan(\|α\|)` |
| `END1/2_ANGLE_Y` | **ÜST GÖRÜNÜŞ (Başlık)** | `B` (Genişlik) | `-Z (SIRT)` yukarı, `+Z (AĞIZ)` aşağı | `Δ = B · tan(\|α\|)` |

---

## Dokümantasyon
- [**Kullanıcı Kılavuzu (USER_GUIDE.md)**](USER_GUIDE.md) — Kurulum, Tekla kullanımı, stok düşümü ve atölye kesim föyü okuma rehberi.
- [**Mimari & Veritabanı (ARCHITECTURE.md)**](ARCHITECTURE.md) — Paket yapısı, `.tmetraj` protokolü, SQLite şeması ve yeni modül ekleme.
- [**Tekla 3D Açı & Kiralite Spesifikasyonu (TEKLA_ANGLES_SPEC.md)**](TEKLA_ANGLES_SPEC.md) — Atölye güvenliği için açı ekseni ve işaret kuralları.
- [**Sürüm & Yayın Süreci (RELEASE_PROCESS.md)**](RELEASE_PROCESS.md) — Yeni sürüm derleme ve GitHub Release adımları.
- [**Değişiklik Geçmişi (CHANGELOG.md)**](CHANGELOG.md) | [**Üçüncü Parti Lisanslar**](THIRD_PARTY_LICENSES.md) | [**Güvenlik**](../.github/SECURITY.md) | [**Katkı Rehberi**](../.github/CONTRIBUTING.md)

---

## Geliştirici Kurulumu & Derleme

```powershell
git clone https://github.com/ADLMedia/FerroCore.git
cd FerroCore
pip install -r requirements-dev.txt

# Birim, veritabanı, headless PDF ve arayüz testleri
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
python -m unittest discover -s tests -v

# Kaynaktan çalıştırma
python run.py

# Tek komutla bağımsız FerroCore.exe + FerroCore_Setup_vX.Y.Z.exe + SHA256SUMS.txt üretimi
.\installer\build_release.ps1
```

## Lisans
Bu proje **MIT Lisansı** altında lisanslanmıştır — detaylar için [LICENSE](../LICENSE) ve [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) dosyalarına bakınız.

---

## ADLMedia Tekla Araçları
- [**TeklaDowngrader**](https://github.com/ADLMedia/TeklaDowngrader) — Yeni sürüm Tekla Structures modellerini (2016–2026+) Tekla Structures 19.0 biçimine dönüştüren Windows masaüstü uygulaması.
- [**Lyta**](https://github.com/ADLMedia/Lyta) — Tekla NC dosyalarını ProNest ve DXF tabanlı nesting yazılımları için dönüştüren araç.
