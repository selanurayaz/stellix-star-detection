# STELLIX — Proje Kuralları

Astronomik görüntülerde otomatik yıldız tespiti ve fotometrik analiz (Sayısal Görüntü İşleme dersi projesi).

## Ortam
- Windows, VS Code, Python 3.13.3, sanal ortam: `.venv`
- Etkinleştirme: `.\.venv\Scripts\Activate.ps1`
- Kurulum: `pip install -r requirements.txt -c constraints.txt && pip install -e . --no-deps`
- Python sürümünü değiştirmeden önce kullanıcıdan onay al.

## Komutlar
- Test: `pytest`
- Lint: `ruff check .`
- Format: `ruff format .`

## Yapı
- `src/stellix/{image_io,preprocessing,detection,photometry,synthetic,evaluation,ui}` — modüller
- `tests/` — pytest testleri; `data/` — veri (FITS dosyaları git'e eklenmez); `results/` — çıktılar

## Kod kuralları
- Kod, dosya ve değişken isimleri İngilizce; açıklamalar ve raporlar Türkçe.
- Type hint ve docstring zorunlu. Modüler, okunabilir kod; gereksiz bağımlılık/karmaşık mimari yok.
- Sahte analiz sonucu veya test metriği üretme; metrikler gerçek çalıştırmalardan gelmeli.
- Büyük FITS dosyalarını ve `.venv` klasörünü GitHub'a yükleme.
- Mevcut kullanıcı değişikliklerini koru.

## Git
- Onay olmadan commit, push veya merge yapma.
- Özellikler `feature/...` branch'lerinde geliştirilir.
- Her aşama sonunda Türkçe rapor hazırla ve kullanıcı onayını bekle.

## Proje kararları
- Google Colab kullanılmayacak; yalnızca yerel geliştirme.
- Şimdilik veritabanı kullanılmayacak.
- Ana gerçek veri kaynağı MAST'tır.
- Sentetik veriler kontrollü algoritma değerlendirmelerinde kullanılır.
- Bilimsel parlaklık ölçümleri için uygun kalibre edilmiş FITS görüntüleri kullanılır.
- Gerçek referans verisi olmadan doğruluk metriği raporlanmaz.
- Bağımlılıklar `requirements.txt` + `constraints.txt` ile sabitlenir; CI aynı sürümleri kurar.
