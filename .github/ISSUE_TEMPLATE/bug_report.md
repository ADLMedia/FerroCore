---
name: Hata Bildirimi / Bug Report
about: FerroCore'da karşılaştığınız bir hatayı, yanlış kesim açısını veya beklenmeyen davranışı bildirin
title: "[BUG] "
labels: bug
assignees: ''
---

## Hata Özeti / Bug Summary
Karşılaştığınız sorunu kısaca açıklayın.

## Ortam Bilgileri / Environment
- **FerroCore Sürümü:** (ör. `v1.0.0`)
- **Tekla Structures Sürümü:** (ör. `2026.0`, `2025.0`, `2023.0`, `19.0`)
- **Çalışma Modu:** (`-- Teklif_Listesi.tmetraj.rpt` / `-- Kesim_Listesi.tmetraj.rpt` / `Tekla Open API`)
- **İşletim Sistemi:** (ör. Windows 11 64-bit)

## Yeniden Üretme Adımları / Steps to Reproduce
1. ...
2. ...
3. ...

## Beklenen vs. Gerçekleşen Davranış / Expected vs. Actual
- **Beklenen:** ...
- **Gerçekleşen:** ... (Mümkünse ekran görüntüsü veya PDF sayfası ekleyin.)

## `.rpt` / `.tmetraj` Çıktısı (Varsa)
Hatalı parçaya ait `H|` veya `P|` satırını aşağıya yapıştırın:
```text
P|UPN160|U|S235JR|...|END
```

## Kesim Açısı & Kesit Detayları (Kesim Föyü Hataları İçin)
- **Profil / Poz:** (ör. `UPN160`, `[]120*60*2`, `IPE300` / `P7`)
- **Görünüş:** (`YAN (Z)` / `ÜST (Y)` / `ÇİFT EKSEN (90° ÇEVİR)`)
- **Tekla Uç Açıları:**
  - `END1_ANGLE_Y`: `...` | `END1_ANGLE_Z`: `...`
  - `END2_ANGLE_Y`: `...` | `END2_ANGLE_Z`: `...`
- **Tekla 3D Modelde Kısa Kalan Kenar:** (ör. `+Y ÜST`, `-Y ALT`, `-Z SIRT`, `+Z AĞIZ`)
