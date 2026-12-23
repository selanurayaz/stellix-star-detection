"""Proje Hakkında page."""

import streamlit as st

from stellix.ui import theme


def render() -> None:
    """Render the about page."""
    theme.header("Proje Hakkında", "Sayısal Görüntü İşleme dersi projesi.")
    st.subheader("Amaç")
    st.write(
        "Astronomik görüntülerde yıldızları otomatik tespit etmek, parlaklıklarını göreli "
        "olarak ölçmek ve iki tespit yaklaşımını kontrollü deneylerle karşılaştırmak."
    )

    st.subheader("Analiz iş akışı")
    st.markdown(
        "1. **FITS okuma:** SCI katmanı, WHT ağırlığı ve metadata; bilimsel piksel değerleri korunur.\n"
        "2. **Geçerli alan maskesi:** sonlu SCI pikseli ve WHT > 0.\n"
        "3. **Ön işleme:** maskeli Gaussian/Median filtre, kaynak maskeli iki geçişli arka plan "
        "tahmini, sigma-clipping gürültü, sigma eşikleme.\n"
        "4. **Tespit:** OpenCV (connected components + yerel maksimum) veya DAOStarFinder.\n"
        "5. **Fotometri:** orijinal görüntüde dairesel apertür ve annulus arka planı.\n"
        "6. **Değerlendirme:** sentetik görüntülerde bire bir eşleştirme; Precision, Recall, F1, "
        "konum ve fotometrik hata, süre."
    )

    st.subheader("Veri kaynağı")
    st.write(
        "Gerçek veri MAST arşivinden (Mikulski Archive for Space Telescopes) alınan Hubble "
        "ACS/WFC F606W, Messier 4 görüntüsüdür (`jbqj01020_drc.fits`, Proposal ID 12602). "
        "Edinme adımları `docs/DATASET.md` içindedir. FITS dosyaları Git'e eklenmez."
    )
    st.link_button("MAST arşivi", "https://mast.stsci.edu/")

    st.subheader("Gerçek ve sentetik veri")
    st.write(
        "Sentetik görüntüler kontrollü değerlendirme içindir: konum ve akılar bilinir. "
        "Gerçek teleskop verisi olarak sunulmaz. Gerçek M4 görüntüsü için referans katalog "
        "olmadığından doğruluk metriği hesaplanmaz; yalnızca yıldız adayı sayıları verilir."
    )

    st.subheader("Kullanılan kütüphaneler")
    st.write("NumPy, SciPy, Astropy, Photutils, OpenCV, pandas, Matplotlib, Plotly, Streamlit.")

    st.subheader("Deneysel sınırlamalar")
    st.markdown(
        "- Sentetik değerlendirmede yıldızlar yalın Gaussian PSF'tir; artefakt ve kalabalık alan "
        "etkileri yoktur, bu yüzden Precision gerçek veriye genellenemez.\n"
        "- Gerçek görüntüde bleed sütunları, kırınım çizgileri ve parlak yıldız haleleri sahte "
        "adaylar üretir; artefakt işareti buluşsaldır ve gerçek yıldızları da işaretleyebilir.\n"
        "- Fotometri göreli ve kalibrasyonsuzdur; mutlak parlaklık veya luminosity iddiası yoktur.\n"
        "- Gerçek veri için FWHM ve apertür değerleri varsayımdır, ölçülmemiştir; doyma seviyesi "
        "bilinmediğinden doyma bayrağı kullanılmaz."
    )
