# STELLIX — Cosmic Observatory

**Astronomik görüntülerde otomatik yıldız tespiti ve göreli fotometrik analiz.**
Sayısal Görüntü İşleme dersi projesi · Geliştirici: Selanur Ayaz

![Genel Bakış](docs/images/01-genel-bakis.jpg)

STELLIX, FITS biçimindeki astronomik görüntülerde yıldız adaylarını iki farklı yöntemle (OpenCV ve Photutils
DAOStarFinder) bulur, aday başına apertür fotometrisi yapar ve iki yöntemi **bilinen yıldız konumlarına sahip sentetik
görüntülerde** nicel olarak karşılaştırır. Gerçek veri olarak NASA/STScI **MAST** arşivinden Hubble ACS/WFC F606W
Messier 4 (M4) görüntüsü kullanılır.

> **Gerçek ve sentetik veri ayrımı.** Doğruluk ölçüleri (Precision, Recall, F1, konum ve fotometrik hata) yalnızca
> konumları bilinen *sentetik* görüntülerde hesaplanır. Gerçek M4 görüntüsü için referans katalog olmadığından yalnızca
> **yıldız adayı sayısı** raporlanır; doğruluk iddia edilmez. Arayüzdeki Güneş ve arka plan yalnızca dekoratiftir.

## Özellikler

| Sayfa | İçerik |
|---|---|
| **Genel Bakış** | Proje istatistikleri (başlık ve kayıtlı sonuçlardan), modül kartları, gerçek M4 ve sentetik önizleme, iş akışı, özet karşılaştırma |
| **Görüntü Analizi** | Yerel M4 / yüklenen FITS / sentetik demo; metadata; kesit seçimi (sürüklenebilir çerçeve) veya tam görüntü; algoritma, sigma, FWHM ve gelişmiş parametreler; 6 ön işleme aşaması arasında geçiş; yakınlaştırma ve koordinat okuma; şüpheli artefakt filtresi; yan yana karşılaştırma |
| **Fotometrik Analiz** | Aday tablosu (sıralama, sayfalama, CSV), güvenilirlik bayrakları, parlaklık dağılımı, en parlak 10 aday, seçilen adayın yakınlaştırılmış görüntüsü ile apertür/annulus sınırları |
| **Sentetik Laboratuvar** | Yıldız sayısı, boyut, FWHM, gürültü (özel dahil), seed, eşik; ground truth üstünde TP/FP/FN, Precision/Recall/F1, konum RMSE; CSV |
| **Algoritma Karşılaştırması** | Kayıtlı 60 deneyin etkileşimli grafikleri, ortalama ± std tabloları, CSV, sonuçlardan türetilen değerlendirme |
| **Proje Hakkında** | Amaç, yöntemler, veri kaynağı, sınırlamalar, animasyonlu iş akışı |

Analiz sonuçları sayfalar arasında korunur; veri kaynağı değiştiğinde eski sonuç temizlenir. Streamlit ile yazılmış
yedek arayüz de korunmuştur (`streamlit run app.py`).

<p>
<img src="docs/images/02-goruntu-analizi.jpg" width="49%" alt="Görüntü Analizi">
<img src="docs/images/03-yan-yana-karsilastirma.jpg" width="49%" alt="Yan yana karşılaştırma">
<img src="docs/images/04-fotometri.jpg" width="49%" alt="Fotometrik Analiz">
<img src="docs/images/05-sentetik-laboratuvar.jpg" width="49%" alt="Sentetik Laboratuvar">
<img src="docs/images/06-algoritma-karsilastirmasi.jpg" width="49%" alt="Algoritma Karşılaştırması">
<img src="docs/images/07-proje-hakkinda.jpg" width="49%" alt="Proje Hakkında">
</p>

Ekran görüntüleri gerçek uygulamadan alınmıştır. Tüm analiz görüntülerinde OpenCV **halka (mor)**, DAOStarFinder
**elmas (turkuaz)** ile işaretlenir; kesik halka şüpheli artefaktı gösterir.

## Mimari

```
 React + TypeScript (web/)  ──/api──▶  FastAPI (src/stellix/api)  ──▶  Python analiz motoru (src/stellix/*)
 Vite · Tailwind · Motion              routes · store · schemas         image_io · preprocessing · detection
 Canvas görüntüleyici · Plotly         bellek içi oturumlar             photometry · synthetic · evaluation
                                                                          │
                      Streamlit yedek arayüzü (app.py) ───────────────────┘
```

- Bilimsel hesaplamalar yalnızca Python motorunda yapılır; API ve arayüz sonuçları değiştirmez ya da üretmez.
- Önizleme görüntüleri **gösterim kopyalarıdır** (siyah zemin, beyaz yıldız); fotometri orijinal piksellerle yapılır.
- Veritabanı ve üyelik yoktur; oturumlar bellekte tutulur (en fazla 3 kaynak, 6 analiz).
- Yüklenen FITS dosyaları: yalnızca `.fits/.fit/.fts`, en fazla 400 MB, sunucuda başlık ve bütünlük denetimi, geçici dosya.

### API uç noktaları

`GET /api/health` · `GET /api/overview` · `GET /api/sources` · `GET /api/sources/{id}` · `GET /api/sources/{id}/preview.png` ·
`POST /api/upload` · `POST /api/analysis` · `GET /api/analysis/{id}/stages/{key}.png` · `GET /api/analysis/{id}/cutout.png` ·
`POST /api/lab` · `GET /api/lab/{id}/image.png` · `GET /api/comparison`. Etkileşimli dokümantasyon: `http://localhost:8000/docs`.

## Teknolojiler

- **Motor:** Python 3.13, NumPy, SciPy, Astropy, Photutils, OpenCV, pandas, Matplotlib
- **API:** FastAPI, Uvicorn, Pydantic
- **Arayüz:** React 19, TypeScript, Vite, Tailwind CSS 4, Motion, Plotly.js, Canvas API, Lucide
- **Yedek arayüz:** Streamlit · **Kalite:** pytest, Ruff, Vitest, ESLint, GitHub Actions

## Algoritmalar

1. **Ön işleme:** sonlu piksel ve WHT > 0 maskesi; maskeli Gaussian/Median filtre; kaynak maskeli iki geçişli arka plan
   tahmini; sigma-clipping gürültü kestirimi; sigma eşikleme.
2. **OpenCV tespiti:** eşiğin üstündeki pikseller → bağlı bileşenler → yerel maksimum ve şekil özellikleri (alan, dairesellik);
   yakın tepelerin ayrıştırılması.
3. **DAOStarFinder:** FWHM'li Gaussian çekirdekle evrişim, eşik üstü yerel maksimumlar, keskinlik/yuvarlaklık süzgeçleri.
4. **Apertür fotometrisi:** dairesel apertür + annulus arka planı, orijinal piksellerde; göreli akı ve göreli kadir
   (−2,5·log10; keyfî sıfır noktası). Kenar, geçersiz piksel, yetersiz arka plan ve sıfır/negatif akı bayraklanır.
   Doyma seviyesi bilinmediğinden doygunluk *değerlendirilemez*.
5. **Artefakt işareti:** çok parlak bir kaynağın eksen çizgisi/halesine düşen sönük adaylar *şüpheli artefakt* olarak
   işaretlenir (buluşsal; gerçek yıldızları da işaretleyebilir).
6. **Değerlendirme:** tespitlerin gerçek konumlarla 2 piksel toleransla **bire bir** (Hungarian) eşleştirilmesi; TP/FP/FN,
   Precision, Recall, F1, konum ve fotometrik hata, süre.

## Veri kaynağı: MAST

Gerçek veri: Hubble ACS/WFC F606W, hedef M4, `jbqj01020_drc.fits` (Proposal ID 12602, ~215,6 MB, 4224 × 4251 piksel).
FITS dosyaları **Git'e eklenmez** (`data/raw/` yoksayılır). Ayrıntılar ve doğrulama notları: [docs/DATASET.md](docs/DATASET.md).

Dosyayı yeniden indirmek (PowerShell, proje kökünde):

```powershell
New-Item -ItemType Directory -Force data\raw | Out-Null
$uri = "https://mast.stsci.edu/api/v0.1/Download/file?uri=mast:HST/product/jbqj01020_drc.fits"
Invoke-WebRequest -Uri $uri -OutFile data\raw\jbqj01020_drc.fits.part -UseBasicParsing   # ikili kip, geçici dosya
(Get-Item data\raw\jbqj01020_drc.fits.part).Length                                     # beklenen: 215642880
Move-Item data\raw\jbqj01020_drc.fits.part data\raw\jbqj01020_drc.fits -Force          # yalnızca boyut doğruysa
python scripts/analyze_fits.py                                                         # bütünlük denetimi + istatistik
```

Elle indirme: <https://mast.stsci.edu/> → Advanced Search → Mission: HST, Proposal ID: 12602 → `jbqj01020` → *Drizzled/DRC* ürünü.
`analyze_fits.py` bütünlük denetimini geçmeyen dosyada analiz yapmaz.

## Kurulum

Gereksinim: Windows, Python 3.13, Node.js 22+.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -c constraints.txt
pip install -e . --no-deps
cd web; npm install; cd ..
```

## Çalıştırma

```powershell
.\start.ps1                 # API (8000) + React (5173), hazır olunca tarayıcıyı açar
.\start.ps1 -Prod           # derlenmiş arayüzü yalnızca 8000 portundan sunar
.\start.ps1 -NoBrowser      # tarayıcı açma
```

`start.ps1` portları ve çalışan sunucuları denetler (çift süreç başlatmaz), API sağlık kontrolü geçmeden arayüzü başlatmaz,
Vite'ın `/api` proxy'si yanıt verene kadar bekler (502 önleme) ve Ctrl+C ile yalnızca kendi başlattığı süreçleri kapatır.
Günlükler `.run/` klasöründedir.

Elle: `uvicorn stellix.api.main:app --port 8000` ve `cd web; npm run dev`. Yedek arayüz: `streamlit run app.py`.

## Testler ve kalite

```powershell
pytest; ruff check .; ruff format --check .; pip check
cd web; npm run typecheck; npm run lint; npm test; npm run build
```

GitHub Actions (`.github/workflows/ci.yml`) Python (ruff, pytest, pip check) ve frontend (typecheck, ESLint, Vitest, build) kontrollerini çalıştırır.

## Deney sonuçları

Sentetik görüntüler (512 × 512, 100 yıldız, Gaussian PSF, Poisson + Gaussian gürültü), her gürültü seviyesinde 10 seed;
iki algoritma aynı görüntüleri aldı ve parametreler sonuçlara göre ayarlanmadı. Değerler ortalamadır
(`results/evaluation/summary.csv`; `python scripts/run_evaluation.py` ile yeniden üretilir — `results/` Git'e eklenmez).

| Gürültü (σ) | Yöntem | Precision | Recall | F1 | Konum RMSE [px] | Tespit [ms] |
|---|---|---|---|---|---|---|
| Düşük (2) | OpenCV | 1,000 | 0,965 | 0,982 | 0,256 | 6,8 |
| Düşük (2) | DAOStarFinder | 1,000 | 0,900 | 0,947 | 0,097 | 42,2 |
| Orta (8) | OpenCV | 1,000 | 0,965 | 0,982 | 0,266 | 7,0 |
| Orta (8) | DAOStarFinder | 1,000 | 0,856 | 0,922 | 0,099 | 47,4 |
| Yüksek (25) | OpenCV | 1,000 | 0,887 | 0,940 | 0,288 | 6,4 |
| Yüksek (25) | DAOStarFinder | 1,000 | 0,718 | 0,836 | 0,105 | 41,5 |

Bu görüntülerde OpenCV daha yüksek recall/F1 ve daha kısa tespit süresi, DAOStarFinder daha düşük konum hatası verdi.
**Gerçek M4 kesiti** (satır 1700, sütun 100, 1000 × 1000 piksel; varsayılan parametreler): OpenCV **314**, DAOStarFinder **273**
yıldız adayı; bunların 150 ve 116'sı şüpheli artefakt olarak işaretlendi. Bunlar **aday sayısıdır, doğruluk ölçüsü değildir**.

## Bilimsel sınırlamalar

- Sentetik yıldızlar yalın Gaussian PSF'tir; kalabalık alan, bleed, kırınım çizgileri ve gerçek PSF yoktur. Sentetik
  Precision değerleri gerçek veriye genellenemez.
- Gerçek görüntüde referans katalog olmadığından Precision/Recall/F1 hesaplanmaz.
- Bleed sütunları, kırınım çizgileri ve parlak yıldız haleleri sahte adaylar üretir. Artefakt işareti buluşsaldır;
  işaretlenmeyen bazı halo kaynakları (ör. çok parlak bir yıldızın halesindeki adaylar) “güvenilir ölçüm” görünebilir.
- Fotometri göreli ve kalibrasyonsuzdur; mutlak parlaklık veya luminosity iddiası yoktur.
- FWHM ve apertür değerleri gerçek veri için varsayımdır (ölçülmemiştir); doyma seviyesi bilinmediğinden doygunluk değerlendirilemez.
- Tam görüntü (4224 × 4251) analizi çok bellek ve zaman gerektirir; Median önizlemesi 2,5 milyon pikselden büyük görüntülerde atlanır.

## Proje yapısı

```
src/stellix/{image_io,preprocessing,detection,photometry,synthetic,evaluation}   bilimsel motor
src/stellix/api/        FastAPI (routes, store, schemas, imaging)
src/stellix/ui/         Streamlit yedek arayüzü modülleri
web/                    React + TypeScript arayüzü
scripts/                analyze_fits.py, run_evaluation.py, ...
tests/  docs/  data/  results/  start.ps1  app.py
```
