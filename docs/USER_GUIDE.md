# FerroCore Kullanıcı Kılavuzu

Bu kılavuz, yapısal çelik mühendisleri ve atölye kesim operatörlerinin **FerroCore v1.0.0** uygulamasını kurulumdan üretime kadar sorunsuz kullanması için hazırlanmıştır.

---

## 1. Kurulum (Bilgisayardan Anlamayan Kullanıcılar İçin)

FerroCore tamamen bağımsız bir Windows uygulamasıdır; **Python veya herhangi bir ek kütüphane kurmanız gerekmez**.

1. `FerroCore_Setup_v1.0.0.exe` dosyasına çift tıklayın.
2. Varsayılan seçenekleri olduğu gibi bırakın:
   - **Masaüstüne FerroCore kısayolu oluştur** (işaretli)
   - **Tekla Structures (19.0 - 2026.0) şablon ve makrolarını otomatik kur** (işaretli)
3. **"Kurulumu Başlat"** butonuna basın.
4. Kurulum bittiğinde:
   - Masaüstünde **FerroCore** kısayolu oluşur,
   - Bilgisayarınızdaki tüm Tekla Structures sürümlerine `-- Teklif_Listesi.tmetraj.rpt`, `-- Kesim_Listesi.tmetraj.rpt`, `FerroCore_Teklif` ve `FerroCore_Kesim` makroları otomatik yüklenir,
   - `.tmetraj` dosyaları doğrudan `FerroCore.exe` ile ilişkilendirilir.

> **Not:** İleride bilgisayarınıza yeni bir Tekla sürümü yüklerseniz, FerroCore içinde **Ayarlar → Tekla Entegrasyonunu Güncelle** butonuna bir kez basmanız yeterlidir.

---

## 2. Tekla Structures İçinden Kullanım

### A. Doğrudan Kesim Föyü PDF Almak (Program Açılmadan)
1. Tekla'da **Drawings & Reports → Reports** penceresini açın ve **`-- Kesim_Listesi.tmetraj`** şablonunu seçip **Create from all** (veya **Create from selected**) butonuna basın.
   - *Alternatif:* Tekla Uygulamalar & Bileşenler / Makrolar panelinden **`FerroCore_Kesim`** makrosunu çalıştırabilirsiniz.
2. **FerroCore penceresi açılmaz.** Arka planda ~1–2 saniye içinde 300 DPI vektörel **Kesim Föyü PDF** oluşturulur, modelin `Reports` klasörüne kaydedilir ve varsayılan PDF görüntüleyicinizde otomatik açılır.

### B. Teklif Metrajı & Stok Düşümü İçin FerroCore Stüdyo'yu Açmak
- **Yöntem 1 (Rapor ile):** Tekla'da **`-- Teklif_Listesi.tmetraj`** raporunu çalıştırın; FerroCore otomatik açılır ve veriyi yükler.
- **Yöntem 2 (Canlı Open API — Çoklu Oturum / İki Bina Seçimi):**
  1. Masaüstünden **FerroCore**'u açın ve **"Tekla'dan Çek (API)"** butonuna tıklayın.
  2. Açık tüm Tekla oturumları (19.0, 2023.0, 2025.0, 2026.0) listelenir.
  3. Aynı modelde yan yana 2 bina varsa, Tekla'da sadece metrajını istediğiniz binayı seçin ve FerroCore'da **"Sadece Seçili Elemanlar"** seçeneği ile veriyi çekin.

---

## 3. Metraj, Stok Düşümü ve Excel Çıktısı

- **Proje Net (kg) vs. Sipariş Brüt (kg):**
  - **Proje Net (kg):** Tekla'dan gelen gerçek kesilmiş/delinmiş net proje ağırlığıdır.
  - **Sipariş Brüt (kg):** Toplam gereken metrajdan eldeki stok düşüldükten sonra ticari boylara (6 m, 12 m veya özel) yuvarlanarak hesaplanan satın alma brüt ağırlığıdır.
- **Stok Düşümü:**
  - Tablodaki sarı renkli **Stok (m / kg)** hücrelerine doğrudan yazabilir veya sağdaki düzenleme panelindeki `+6 m` / `+12 m` hızlı butonlarını kullanabilirsiniz.
- **Plakalar, Gijonlar ve Somunlar:**
  - `PL`, `BL` ve `BLL` profilleri otomatik olarak **Plaka Kesimleri** altında toplanır.
  - `D16`, `D20` gibi dolu yuvarlak gijonlar ve `Nut_m*` somunlar **Proje Toplam Ağırlığı**na dahildir; **Bağlantı Elemanları** sekmesinde tek tabloda (gijonlar hem kesim adet hem 1 m yuvarlanmış boy olarak) gösterilir.
- **Excel Teklif Çıktısı:** **"Excel Teklif Oluştur"** butonuna bastığınızda diyalog sormadan 5 sayfalı, canlı Excel formüllü `.xlsx` dosyası oluşturulur ve doğrudan Excel'de açılır.

---

## 4. Atölye 2D Kesim Föyü PDF'ini Okuma Rehberi

Kesim Föyü yazıcıdan siyah-beyaz veya renkli çıktı alındığında minimum mürekkep harcayacak şekilde tasarlanmıştır:

1. **Kesim Listesi Tablosu (İlk Sayfalar):**
   - Sütun sırası: **`Poz | Adet | Profil | Uzunluk (mm) | Açı / Kesim | Ağırlık (kg) | ✓`**
   - Her profil grubu kendi içinde poz numarasına göre **küçükten büyüğe** sıralıdır ve her profil toplamının altında boşluk bulunur.
2. **2D Açılı Kesim Çizim Kartları (Yalnızca Açılı Parçalar):**
   - **Düz (90°) parçalar için gereksiz çizim basılmaz.**
   - **Üst Başlık Renk Kodlaması:**
     - **Kırmızı çerçeve:** Kesim açısı veya **`ÇİFT AÇI (90° ÇEVİR)`** uyarısı
     - **Lacivert/Mavi:** **`TAM BOY: X.XXX mm`**
     - **Yeşil çerçeve:** **`XX ADET`**
   - **1:1 Eş Ölçekli Kesit (`KESİT A-A`) & Kesit İşareti (`┌────►`):**
     - Sol taraftaki kesit, sağdaki parça görünüşüyle **birebir aynı ölçekte ve yatayda kenar kenara hizalıdır**.
     - `ÜST GÖRÜNÜŞ` çizimlerinde `UPN` (`⊓`) ve `L` (`┌`) kesitleri otomatik 90° döndürülür; **`SIRT` (dolu kenar) her zaman üstte, `AĞIZ` (açık uç) her zaman alttadır.**
   - **Kırmızı Tebeşir Ölçüleri (`Δ` mm):** Testere açı kaçırmasına karşı malzeme üzerine işaretlenecek geri çekme mesafesi (mm) kırmızı renkle doğrudan kesik ucun yanında verilir.
   - **90° Çevirmeli (Çift Eksenli) Parçalar:**
     - Üst yarıda **`1. KESİM — YAN GÖRÜNÜŞ (KESİT A-A)`**, alt yarıda **`2. KESİM (90° ÇEVİR) — ÜST GÖRÜNÜŞ (KESİT B-B)`** olmak üzere çift resim sunulur.

---

### Kesim Planı PDF (Ekli)

Sol menüdeki **`Kesim Planı PDF (Ekli)`** düğmesi, kalan parçaya yeni boy ekleyerek çalışan atölyeler için testere föyü üretir.

- **Her satır testereye konan malzemedir.** Soldaki sayı yeni boyun numarasıdır; parçalar soldan sağa sırayla kesilir.
- **Gri bölüm** önceki boydan kalan parça, **kırmızı çizgi** ek yeridir. Sağdaki sayı, sonraki boya aktarılacak kalandır.
- **Açılı ekte testere çevrilmez:** yeni boyun ucu aynı açıyla kesilip kalan parçanın açılı ucuna kaynatılır, kalan parçanın düz ucu öne gelir.
- Boy uzunluğu Metraj Özeti'ndeki **Ticari Boy Seçimi**nden, testere payı ve en kısa ek parçası **Ayarlar**dan alınır. Eldeki stok metrajı plandan düşülmez.
- Gijon, aşık ve paneller plana girmez; ilk sayfada listelenir.

---

## 5. Sık Karşılaşılan Sorular (SSS)

- **Tekla'da raporu çalıştırdım ama FerroCore açılmadı:**
  - `Ayarlar → Tekla Entegrasyonunu Güncelle` butonuna basın veya kurulum klasöründen `FerroCore.exe --install-tekla` komutunu çalıştırın.
- **Kişisel ayarlarım ve çıktı geçmişim nerede saklanıyor?**
  - `%LOCALAPPDATA%\FerroCore\ferrocore.db` (SQLite) dosyasında yerelde saklanır; uygulama kaldırılsa bile veritabanınız korunur.
