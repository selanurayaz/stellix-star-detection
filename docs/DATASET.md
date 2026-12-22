# STELLIX Veri Seti: HST/ACS M4 (F606W)

> **Durum: doğrulandı.** `data/raw/jbqj01020_drc.fits` MAST Download API ile ikili kipte
> yeniden indirildi; bütünlük, HDU yapısı ve boyut doğrulandı. İlk kopya bozuktu (aşağıya bakın).
> Gözlem bilgileri FITS başlıklarından okunmuştur.

## Kaynak

- Arşiv: MAST (Mikulski Archive for Space Telescopes) — <https://mast.stsci.edu/>
- Arama: MAST Portal → Mission: HST → `Proposal ID = 12602` veya aşağıdaki kök ad (`jbqj01020`).
- Yerel dosya adı: `data/raw/jbqj01020_drc.fits` (Git'e eklenmez, `.gitignore` kapsamındadır).

## Başlıklardan doğrulanan gözlem bilgileri

| Alan | Değer | Durum |
|------|-------|-------|
| TELESCOP | HST | Doğrulandı |
| INSTRUME / DETECTOR | ACS / WFC | Doğrulandı |
| FILTER1 / FILTER2 | F606W / CLEAR2L | Doğrulandı (etkin filtre F606W; `FILTER` anahtarı yok) |
| TARGNAME | `M-4` | Doğrulandı (M4 ile uyumlu yazım) |
| EXPTIME | 2228.0 s | Doğrulandı |
| DATE-OBS | 2012-04-16 | Doğrulandı |
| PROPOSID | 12602 | Doğrulandı |
| ROOTNAME / FILENAME | `jbqj01020_drc.fits` | Doğrulandı |
| BUNIT (SCI) | ELECTRONS/S | Doğrulandı |
| NDRIZIM | 8 girdi görüntüsü (örn. `jbqj01hpq_flc.fits`, `jbqj01htq_flc.fits`) | Doğrulandı |
| PHOTFLAM / PHOTPLAM / PHOTZPT | 7.859586475e-20 / 5921.8911 / -21.1 | Başlıktan okundu |
| WCS (SCI) | TAN projeksiyonu, CRVAL = (245.9587°, −26.5981°), piksel ölçeği ≈ 0.05″ | Başlıktan okundu |

"Dosya türü DRC" bilgisi dosya adındaki `_drc` son ekinden gelir (drizzle ile birleştirilmiş,
CTE düzeltmeli görüntü); ayrıca bir başlık anahtarıyla doğrulanmamıştır.

## FITS veri yapısı

| HDU | Ad | Boyut | Tip | Görev |
|-----|----|-------|-----|-------|
| 0 | PRIMARY | veri yok | — | Gözlem/işlem başlıkları |
| 1 | SCI | 4224 × 4251 (genişlik × yükseklik) | float32 | Bilimsel görüntü (ELECTRONS/S); **analizde kullanılan katman** |
| 2 | WHT | 4224 × 4251 | float32 | Ağırlık haritası (0 = veri yok); kapsama maskesi için kullanılabilir |
| 3 | CTX | 4224 × 4251 | int32 | Her pikseli oluşturan girdi görüntülerinin bit maskesi |
| 4 | HDRTAB | tablo | — | Girdi pozlamalarının başlık tablosu |

Beş HDU de ayrıştırılmıştır; ayrıştırılamayan kuyruk verisi yoktur.
## Dosya boyutu

- Yerel kopya: **215.642.880 bayt (≈ 215,6 MB, 2880'in katı)**; beklenen boyutla uyumludur.

## Doğrulama sonucu (ilk kopya bozuktu)

`stellix.image_io.check_integrity` ile ve elle yapılan ham bayt incelemesiyle:

- SCI verisinden sonra **249.193.235 bayt** ayrıştırılamayan içerik vardır; dosya boyutu 2880'in katı değildir.
- Hem bu kuyruk bölgesi hem de SCI veri bloğu çok sayıda `EF BF BD` (UTF-8 "yedek karakter")
  dizisi ve `\r\n` içerir. Bu, ikili dosyanın metin kipinde (UTF-8 kodlama/çözme) kopyalanıp
  aktarıldığının tipik işaretidir.
- SCI içinde fiziksel olarak anlamsız değerler vardır (en büyük değer ≈ 3,4×10³⁸, ortalama taşar).
- Başlıklardaki `CHECKSUM`/`DATASUM` anahtarları dosyada yoktur, bu nedenle MAST'ın sağlama
  toplamıyla karşılaştırma yapılamamıştır.

Sonuç: ilk kopya (321.101.075 bayt) kullanılamazdı ve MAST'tan yeniden indirilerek (215.642.880 bayt) değiştirildi.
Yeni kopyada check_integrity sorun bulmadı. CHECKSUM/DATASUM anahtarları yeni dosyada da yoktur; bu yüzden MAST sağlamasıyla karşılaştırma yapılamamıştır.
Dosya metin düzenleyicide açılıp kaydedilmemelidir.

## Dosyanın yeniden edinilmesi

Otomatik: `GET https://mast.stsci.edu/api/v0.1/Download/file?uri=mast:HST/product/jbqj01020_drc.fits` (ikili kipte, geçici dosyaya akıtarak).

Kimlikler (başlıklardan): Proposal ID **12602**, kök ad **jbqj01020**, ürün **`jbqj01020_drc.fits`**,
girdi pozlamaları `jbqj01hpq_flc.fits` ve `jbqj01htq_flc.fits` (ve diğerleri).

1. <https://mast.stsci.edu/> → MAST Portal → Advanced Search, Mission = HST, Proposal ID = 12602.
2. `jbqj01020` gözlemini bulun, "Drizzled/DRC" ürününü (`jbqj01020_drc.fits`) indirin.
3. Dosyayı `data/raw/` altına koyun ve doğrulayın:
   `python scripts/analyze_fits.py` (bütünlük denetimi başarısızsa analiz yapılmaz).

## Neden bu veri seçildi

- Küresel yıldız kümesi M4 çok sayıda yıldız içerir; yıldız tespiti için yoğun, gerçek bir sahne sunar.
- HST/ACS görüntüleri keskin PSF'ye sahiptir; kalibre edilmiş (ELECTRONS/S, PHOTFLAM tanımlı) ve
  WCS içerir, bu da ileride fotometri ve katalog karşılaştırmasına olanak tanır.
- MAST, projenin belirlenen ana gerçek veri kaynağıdır.

## Bilimsel kullanım sınırlamaları

- Kalabalık alan: M4'ün çekirdeğine yakın bölgelerde yıldızlar üst üste biner; basit tespit/apertür
  fotometrisi kalabalık kaynaklı hata taşır.
- Drizzle ürünü olduğundan komşu piksellerin gürültüsü ilişkilidir; piksel başına istatistikler
  bağımsız gürültü varsayımıyla yorumlanmamalıdır.
- Kapsama alanı dışında kalan pikseller WHT = 0 ile belirlenir; WHT yeniden indirilen dosyada
  doğrulanmadan kapsama maskesi kullanılmamalıdır.
- Gerçek bir referans katalog (yer gerçeği) olmadan tespit doğruluğu raporlanmaz.
- Sentetik test görüntüleri (Aşama 3) kontrollü değerlendirme içindir; gerçek veri yerine sunulmaz.

