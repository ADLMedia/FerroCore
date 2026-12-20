## Değişiklik Özeti / Summary
Bu PR ile yapılan değişiklikleri kısaca açıklayın.

## Değişiklik Türü / Type of Change
- [ ] Hata düzeltmesi (Bug fix)
- [ ] Yeni özellik (Feature)
- [ ] 2D CAD kesim çizimi / Tekla açı hesaplaması (`src/ferrocore/cad/`, `src/ferrocore/exporters/`)
- [ ] CI/CD, derleme veya kurulum (`installer/`, `.github/`)
- [ ] Dokümantasyon (`README.md`, `docs/`)

## Doğrulama Kontrol Listesi / Verification Checklist
- [ ] Birim, SQLite veritabanı ve headless PDF/UI testleri yerel olarak geçti:
  ```powershell
  $env:QT_QPA_PLATFORM = "offscreen"
  $env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
  python -m unittest discover -s tests -v
  ```
- [ ] `src/ferrocore/cad/` veya açı hesaplamaları değiştirildiyse [docs/TEKLA_ANGLES_SPEC.md](docs/TEKLA_ANGLES_SPEC.md) kuralları doğrulandı.
- [ ] Yeni bağımlılık eklendiyse `requirements.txt`, `pyproject.toml` ve `docs/THIRD_PARTY_LICENSES.md` güncellendi.
- [ ] Kullanıcıyı etkileyen değişiklikler `docs/CHANGELOG.md` dosyasına işlendi.
