# STELLIX Yol Haritası

| Aşama | Kapsam | Durum |
|-------|--------|-------|
| 1 | Proje altyapısı (venv, klasör yapısı, bağımlılıklar, CI, smoke testleri) | Tamamlandı |
| 2 | FITS okuma, temel görüntü analizi ve görselleştirme (gerçek M4 verisi doğrulandı) | Tamamlandı |
| 3 | Sentetik görüntü üreteci (ground truth ile) ve ön işleme (Gaussian/Median filtre, arka plan, sigma-clipping gürültü, eşikleme, maske) | Tamamlandı |
| 4 | OpenCV tabanlı yıldız tespit algoritması (eşikleme, connected components, yerel maksimum) | Tamamlandı |
| 5 | Photutils DAOStarFinder ile karşılaştırma (ortak tablo, çalışma süresi) | Tamamlandı |
| 6 | Apertür fotometrisi ve parlaklık analizi (göreli parlaklık; kalibrasyonsuz mutlak değer yok) | Tamamlandı |
| 7 | Değerlendirme: Precision, Recall, F1-score, MAE, çalışma süresi (sentetik: 3 gürültü × 10 seed; gerçek görüntüde yalnızca aday sayısı) | Tamamlandı |
| 8 | Streamlit analiz arayüzü (6 sayfa: Genel Bakış, Görüntü Analizi, Fotometrik Analiz, Sentetik Laboratuvar, Algoritma Karşılaştırması, Proje Hakkında; `streamlit run app.py`) | Streamlit sürümü tamamlandı (yedek) |
| 8b | React + FastAPI arayüzü (Cosmic Observatory): 6 sayfa gerçek API ile entegre; `start.ps1` ile tek komutla başlatma; CI'da frontend kontrolleri | Tamamlandı |
| 9 | Dokümantasyon (README, ekran görüntüleri), finalizasyon kontrolleri ve final raporu | Tamamlandı (commit/PR onayı bekleniyor) |
| 10 | Sunum ve teslim | Planlandı |

## Proje Kararları

- Google Colab kullanılmayacak; geliştirme tamamen yerel ortamda yapılacak.
- Şimdilik veritabanı kullanılmayacak; veriler dosya tabanlı tutulacak.
- Ana gerçek veri kaynağı **MAST** (Mikulski Archive for Space Telescopes) olacak.
- Sentetik veriler, kontrollü algoritma değerlendirmelerinde (bilinen yıldız konumu ve parlaklığı) kullanılacak.
- Bilimsel parlaklık ölçümleri için uygun şekilde kalibre edilmiş FITS görüntüleri kullanılacak.
- Gerçek referans verisi (ground truth / katalog) olmadan doğruluk metriği raporlanmayacak.

