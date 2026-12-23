"""Genel Bakış page."""

import plotly.graph_objects as go
import streamlit as st

from stellix.image_io import compute_display_limits, normalize_for_display
from stellix.synthetic import SyntheticConfig, generate_synthetic_image
from stellix.ui import figures, services, theme


@st.cache_data(show_spinner=False)
def _synthetic_sample() -> list:
    """Return a medium-noise synthetic preview (uint8) and its star count."""
    res = generate_synthetic_image(SyntheticConfig(gaussian_sigma=8.0, seed=2024))
    display = normalize_for_display(res.image, stretch="asinh")
    return [(255 * display).astype("uint8"), len(res.truth)]


def _real_preview(path) -> go.Figure:
    stamp = path.stat().st_mtime
    arr = services.preview_array(str(path), stamp, 8)
    display = normalize_for_display(arr, compute_display_limits(arr), "asinh")
    return figures.image_figure((255 * display).astype("uint8"), (0, 0), 8)


def render() -> None:
    """Render the overview page."""
    theme.header(
        "STELLIX",
        "Astronomik görüntülerde otomatik yıldız tespiti ve fotometrik analiz. Proje, OpenCV ve "
        "Photutils DAOStarFinder tabanlı iki tespit yöntemini sentetik (ground truth'lu) ve gerçek "
        "HST verisi üzerinde karşılaştırır.",
    )
    left, right = st.columns(2)
    with left:
        st.markdown(theme.data_tag("real"), unsafe_allow_html=True)
        st.subheader("Gerçek veri: Messier 4")
        files = services.list_local_fits()
        if files:
            path = files[0]
            info = services.header_summary(str(path), path.stat().st_mtime)
            kw = info["keywords"]
            st.plotly_chart(_real_preview(path), width="stretch")
            scale = f"{info['pixel_scale']:.3f} ″/piksel" if info["pixel_scale"] else "bilinmiyor"
            st.table(
                {
                    "Dosya": path.name,
                    "Teleskop": kw.get("TELESCOP") or "-",
                    "Kamera / dedektör": f"{kw.get('INSTRUME') or '-'} / {kw.get('DETECTOR') or '-'}",
                    "Filtre": info["filter"] or "-",
                    "Hedef": kw.get("TARGNAME") or "-",
                    "Boyut (piksel)": f"{info['shape'][1]} × {info['shape'][0]}",
                    "Çözünürlük": scale,
                    "Dosya boyutu": f"{info['size_mb']:.1f} MB",
                }
            )
        else:
            st.info(
                "Yerel FITS dosyası bulunamadı (`data/raw/`). Edinme adımları için "
                "`docs/DATASET.md` dosyasına bakın; bu sırada sentetik demo kullanılabilir."
            )
    with right:
        st.markdown(theme.data_tag("synth"), unsafe_allow_html=True)
        st.subheader("Sentetik veri örneği")
        preview, n_stars = _synthetic_sample()
        st.plotly_chart(figures.image_figure(preview, (0, 0), 1), width="stretch")
        st.caption(
            f"512 × 512, {n_stars} yıldız, orta gürültü. Konum ve akı değerleri bilinir "
            "(ground truth); bu görüntü gerçek teleskop verisi değildir."
        )

    st.subheader("Yöntemler")
    c1, c2, c3 = st.columns(3)
    c1.markdown(
        "**Ön işleme**  \nGaussian / Median filtre, kaynak maskeli arka plan tahmini, "
        "sigma-clipping gürültü, sigma eşikleme."
    )
    c2.markdown(
        "**Tespit**  \nOpenCV (connected components + yerel maksimum) ve "
        "DAOStarFinder; ortak aday tablosu."
    )
    c3.markdown(
        "**Fotometri**  \nDairesel apertür + annulus arka planı. Yalnızca göreli akı ve "
        "göreli kadir; kalibrasyon yok."
    )

    st.subheader("Deneysel bulgular")
    results = services.load_results()
    if results is None:
        st.info("Kayıtlı deney sonucu yok. `python scripts/run_evaluation.py` ile üretin.")
    else:
        s = results["summary"]
        cols = ["level", "method", "precision_mean", "recall_mean", "f1_mean", "n_runs"]
        view = s[cols].rename(
            columns={
                "level": "Gürültü",
                "method": "Yöntem",
                "n_runs": "Seed sayısı",
                "precision_mean": "Precision",
                "recall_mean": "Recall",
                "f1_mean": "F1",
            }
        )
        st.dataframe(view.round(3), width="stretch", hide_index=True)
        st.caption(
            "Sentetik görüntülerde ortalamalar. Gerçek M4 görüntüsü için doğruluk metriği "
            "yoktur: referans katalog bulunmadığından yalnızca aday sayısı raporlanır."
        )
