"""Görüntü Analizi page."""

import numpy as np
import streamlit as st

from stellix.image_io import FitsReadError, compute_display_limits, normalize_for_display
from stellix.synthetic import SyntheticConfig, generate_synthetic_image
from stellix.ui import figures, pipeline, services, theme
from stellix.ui.services import SourceData

SOURCES = ("Yerel M4 FITS", "FITS dosyası yükle", "Sentetik demo")
FULL_IMAGE_WARN_PIXELS = 4_000_000


def _synthetic_demo() -> SourceData:
    res = generate_synthetic_image(SyntheticConfig(gaussian_sigma=8.0, seed=2024))
    return SourceData("Sentetik demo (512×512, seed 2024)", "synthetic", res.image, None, None, 3.0)


def _pick_source(choice: str) -> SourceData | None:
    """Return the selected source or ``None`` (after showing a message)."""
    if choice == SOURCES[2]:
        return _synthetic_demo()
    if choice == SOURCES[0]:
        files = services.list_local_fits()
        if not files:
            st.warning(
                "`data/raw/` içinde FITS dosyası yok. Dosyayı edinme adımları `docs/DATASET.md` "
                "içinde; şimdilik 'Sentetik demo' veya 'FITS dosyası yükle' seçeneğini kullanın."
            )
            return None
        path = st.selectbox("Dosya", files, format_func=lambda p: p.name)
        try:
            return services.load_local(path)
        except FitsReadError as exc:
            st.error(f"Dosya okunamadı: {exc}")
            return None
    uploaded = st.file_uploader("FITS dosyası (en fazla 400 MB)", type=["fits", "fit", "fts"])
    if uploaded is None:
        return None
    key = (uploaded.name, uploaded.size)
    if st.session_state.get("upload_key") != key:
        try:
            with st.spinner("Yüklenen dosya okunuyor ve doğrulanıyor..."):
                st.session_state["upload_data"] = services.load_upload(uploaded)
            st.session_state["upload_key"] = key
        except FitsReadError as exc:
            st.session_state.pop("upload_key", None)
            st.error(f"Geçersiz FITS dosyası: {exc}")
            return None
    return st.session_state["upload_data"]


def _metadata_table(source: SourceData) -> None:
    if source.metadata is None:
        st.caption("Sentetik görüntü: FITS metadata'sı yok.")
        return
    kw = source.metadata.keywords
    shown = {k: ("eksik" if v is None else v) for k, v in kw.items()}
    shown["Etkin filtre"] = source.metadata.effective_filter or "eksik"
    if source.metadata.wcs:
        shown["Piksel ölçeği (″)"] = f"{source.metadata.wcs.pixel_scale_arcsec[0]:.4f}"
    st.dataframe(
        [{"Alan": k, "Değer": str(v)} for k, v in shown.items()], width="stretch", hide_index=True
    )


def _preview_figure(source: SourceData):
    data = source.data
    stride = max(1, int(np.ceil(max(data.shape) / 900)))
    small = data[::stride, ::stride]
    display = normalize_for_display(small, compute_display_limits(small), "asinh")
    return figures.image_figure((255 * display).astype("uint8"), (0, 0), stride)


def _parameter_form(source: SourceData):
    """Draw the analysis form; return the submitted values or ``None``."""
    h, w = source.data.shape
    big = max(h, w) > 1500
    with st.form("analysis_form"):
        c1, c2, c3 = st.columns(3)
        methods = c1.multiselect(
            "Algoritmalar",
            ["opencv", "dao"],
            default=["opencv", "dao"],
            format_func=lambda m: theme.METHOD_LABELS[m],
        )
        n_sigma = c2.slider("Sigma eşiği", 2.0, 10.0, 5.0, 0.5)
        fwhm = c3.slider("FWHM [piksel]", 1.5, 8.0, float(source.default_fwhm), 0.1)
        c4, c5, c6 = st.columns(3)
        region_mode = c4.radio(
            "Bölge", ["Kesit", "Tam görüntü"], index=0 if big else 1, horizontal=True
        )
        size = c5.select_slider("Kesit boyutu", [250, 500, 1000, 1500, 2000], value=1000)
        if (h, w) == (4251, 4224):
            y0_default, x0_default = 1700, 100
        else:
            y0_default, x0_default = max((h - size) // 2, 0), max((w - size) // 2, 0)
        c7, c8 = st.columns(2)
        y0 = c7.number_input("Kesit başlangıç satırı (y)", 0, max(h - 1, 0), int(y0_default))
        x0 = c8.number_input("Kesit başlangıç sütunu (x)", 0, max(w - 1, 0), int(x0_default))
        with st.expander("Gelişmiş: ön işleme ve fotometri"):
            g1, g2 = st.columns(2)
            gsigma = g1.slider("Gaussian σ [piksel]", 0.5, 4.0, round(fwhm / 2, 2), 0.05)
            box = g2.select_slider("Arka plan kutusu [piksel]", [32, 64, 128], value=64)
            ap_default, an_default = pipeline.default_apertures(fwhm)
            a1, a2, a3 = st.columns(3)
            ap = a1.number_input("Apertür yarıçapı", 1.0, 30.0, float(ap_default), 0.25)
            an_in = a2.number_input("Annulus iç yarıçap", 2.0, 40.0, float(an_default[0]), 0.25)
            an_out = a3.number_input("Annulus dış yarıçap", 3.0, 60.0, float(an_default[1]), 0.25)
        submitted = st.form_submit_button("Analizi başlat", type="primary")
    if not submitted:
        return None
    if not methods:
        st.error("En az bir algoritma seçin.")
        return None
    if not (an_in > ap and an_out > an_in):
        st.error("Annulus, apertürün dışında olmalı (iç yarıçap > apertür, dış > iç).")
        return None
    params = pipeline.AnalysisParams(
        tuple(methods), n_sigma, fwhm, gsigma, box, ap, (an_in, an_out)
    )
    return params, region_mode, size, int(y0), int(x0)


def _run(source: SourceData, form) -> None:
    params, region_mode, size, y0, x0 = form
    h, w = source.data.shape
    if region_mode == "Tam görüntü":
        ys, xs = slice(0, h), slice(0, w)
    else:
        ys, xs = slice(y0, min(y0 + size, h)), slice(x0, min(x0 + size, w))
    if ys.stop - ys.start < 64 or xs.stop - xs.start < 64:
        st.error("Seçilen kesit çok küçük (en az 64 × 64 piksel). Başlangıç konumunu değiştirin.")
        return
    # Views into the shared read-only arrays; the engine never writes to them.
    image = source.data[ys, xs]
    weight = None if source.weight is None else source.weight[ys, xs]
    try:
        with st.status("Analiz çalışıyor...", expanded=True) as status:
            st.write(f"Bölge: satır {ys.start}-{ys.stop}, sütun {xs.start}-{xs.stop}")
            st.write("Ön işleme, tespit ve fotometri...")
            result = pipeline.analyze(
                image, weight, (ys.start, xs.start), params, source.label, source.kind
            )
            status.update(label="Analiz tamamlandı", state="complete", expanded=False)
    except (ValueError, MemoryError) as exc:
        st.error(f"Analiz başarısız: {exc}")
        return
    st.session_state["analysis"] = result


def _show_results(result: pipeline.AnalysisResult) -> None:
    st.markdown(
        theme.data_tag("real" if result.kind == "real" else "synth"), unsafe_allow_html=True
    )
    st.caption(
        f"Analiz edilen: {result.label} · bölge başlangıcı (satır, sütun) = {result.origin} · "
        f"boyut {result.shape[1]} × {result.shape[0]}"
    )
    cols = st.columns(len(result.tables) + 1)
    for col, (method, table) in zip(cols, result.tables.items(), strict=False):
        col.metric(
            f"{theme.METHOD_LABELS[method]} adayları",
            len(table),
            f"{result.timings[method] * 1000:.0f} ms tespit",
            delta_color="off",
        )
    cols[-1].metric("Ön işleme süresi", f"{result.timings['preprocess']:.2f} s")
    st.caption(
        "Sayılar yıldız adaylarıdır; gerçek görüntüde referans katalog olmadığı için "
        "doğruluk ölçüsü değildir."
    )
    for note in result.notes:
        st.info(note)

    tab_pre, tab_det = st.tabs(["Ön işleme", "Tespit"])
    with tab_pre:
        stage = st.selectbox("Aşama", list(result.stages))
        st.plotly_chart(
            figures.image_figure(result.stages[stage], result.origin, result.stride),
            width="stretch",
        )
        st.caption(
            f"Yumuşatılmış, arka planı çıkarılmış görüntüde sigma-clipping gürültü σ = "
            f"{result.noise:.4g} (görüntü birimi); geçerli piksel: {result.n_valid:,}. "
            "Önizlemeler yalnızca görselleştirme içindir; ölçümler orijinal piksellerle yapılır."
        )
    with tab_det:
        _detection_view(result)


def _detection_view(result: pipeline.AnalysisResult) -> None:
    c1, c2, c3 = st.columns([1, 1, 2])
    base = c1.selectbox("Zemin görüntü", ["Orijinal", "Arka planı çıkarılmış"])
    show_markers = c2.toggle("Adayları işaretle", value=True)
    suspect_mode = c3.radio(
        "Şüpheli artefaktlar", ["Hepsini göster", "Gizle", "Yalnızca şüpheliler"], horizontal=True
    )
    shown = {
        m: st.checkbox(f"{theme.METHOD_LABELS[m]} işaretleri", value=True, key=f"show_{m}")
        for m in result.tables
    }
    fig = figures.image_figure(result.stages[base], result.origin, result.stride)
    if show_markers:
        for method, table in result.tables.items():
            if not shown[method]:
                continue
            suspect = table.artifact_suspect
            main = {
                "Hepsini göster": table,
                "Gizle": table[~suspect],
                "Yalnızca şüpheliler": table[suspect],
            }[suspect_mode]
            figures.add_candidates(fig, main, method)
            if suspect_mode == "Hepsini göster" and suspect.any():
                figures.add_suspects(fig, table[suspect], method)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Şüpheli artefakt: çok parlak bir adayın eksen çizgisi veya hale bölgesine düşen "
        "sönük aday. Buluşsal bir işarettir; gerçek yıldızları da içerebilir."
    )


def render() -> None:
    """Render the image analysis page."""
    theme.header(
        "Görüntü Analizi", "FITS dosyası seçin, parametreleri ayarlayın ve analizi başlatın."
    )
    source = _pick_source(st.radio("Veri kaynağı", SOURCES, horizontal=True, key="analysis_source"))
    if source is None:
        if "analysis" in st.session_state:
            _show_results(st.session_state["analysis"])
        return
    st.markdown(
        theme.data_tag("synth" if source.kind == "synthetic" else "real"), unsafe_allow_html=True
    )
    if source.data.size > FULL_IMAGE_WARN_PIXELS:
        st.caption("Büyük görüntü: önizleme küçültülmüştür; analiz orijinal piksellerle yapılır.")
    left, right = st.columns([3, 2])
    left.plotly_chart(_preview_figure(source), width="stretch")
    with right:
        st.markdown("**Metadata**")
        _metadata_table(source)
        st.caption(
            f"Boyut: {source.data.shape[1]} × {source.data.shape[0]} piksel · "
            f"tür: {source.data.dtype}"
            + (
                " · WHT mevcut"
                if source.weight is not None
                else " · WHT yok (yalnızca sonlu piksel maskesi)"
            )
        )
    form = _parameter_form(source)
    if form is not None:
        if form[1] == "Tam görüntü" and source.data.size > FULL_IMAGE_WARN_PIXELS:
            st.warning(
                "Tam görüntü analizi çok bellek ve zaman gerektirir; mümkünse kesit kullanın."
            )
        _run(source, form)
    if "analysis" in st.session_state:
        st.divider()
        _show_results(st.session_state["analysis"])
