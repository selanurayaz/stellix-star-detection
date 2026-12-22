# STELLIX Yol Haritası

| Aşama | Kapsam | Durum |
|-------|--------|-------|
| 1 | Proje altyapısı (venv, klasör yapısı, bağımlılıklar, CI, smoke testleri) | Tamamlandı |
| 2 | FITS okuma, temel görüntü analizi ve görselleştirme (gerçek M4 verisi doğrulandı) | Tamamlandı |
| 3 | Sentetik görüntü üreteci (ground truth ile) ve ön işleme (Gaussian/Median filtre, arka plan, sigma-clipping gürültü, eşikleme, maske) | Tamamlandı (onay bekliyor) |
| 4 | OpenCV tabanlı yıldız tespit algoritması | Planlandı |
| 5 | Photutils DAOStarFinder ile karşılaştırma | Planlandı |
| 6 | Apertür fotometrisi ve parlaklık analizi | Planlandı |
| 7 | Değerlendirme: Precision, Recall, F1-score, MAE, çalışma süresi | Planlandı |
| 8 | Streamlit analiz arayüzü | Planlandı |
| 9 | Dokümantasyon, final raporu ve sunum | Planlandı |

## Proje Kararları

- Google Colab kullanılmayacak; geliştirme tamamen yerel ortamda yapılacak.
- Şimdilik veritabanı kullanılmayacak; veriler dosya tabanlı tutulacak.
- Ana gerçek veri kaynağı **MAST** (Mikulski Archive for Space Telescopes) olacak.
- Sentetik veriler, kontrollü algoritma değerlendirmelerinde (bilinen yıldız konumu ve parlaklığı) kullanılacak.
- Bilimsel parlaklık ölçümleri için uygun şekilde kalibre edilmiş FITS görüntüleri kullanılacak.
- Gerçek referans verisi (ground truth / katalog) olmadan doğruluk metriği raporlanmayacak.


