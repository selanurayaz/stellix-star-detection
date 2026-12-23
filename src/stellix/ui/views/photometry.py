"""Fotometrik Analiz page."""

import streamlit as st

from stellix.photometry import FLAG_COLUMNS
from stellix.ui import figures, theme

FLAG_LABELS = {
    "flag_edge": "Görüntü kenarına yakın",
    "flag_invalid": "Geçersiz/kapsama dışı piksel içeriyor",
    "flag_saturated": "Doygun",
    "flag_bad_background": "Yetersiz arka plan pikseli",
    "flag_nonpositive_flux": "Sıfır veya negatif akı",
}


def render() -> None:
    """Render the photometry page for the latest analysis."""
    theme.header(
        "Fotometrik Analiz",
        "Apertür fotometrisi orijinal (filtrelenmemiş) piksel değerleriyle yapılır. Yalnızca "
        "göreli akı ve göreli kadir verilir; kalibrasyon olmadan mutlak parlaklık iddia edilmez.",
    )
    result = st.session_state.get("analysis")
    if result is None:
        st.info("Önce 'Görüntü Analizi' sayfasında bir analiz başlatın.")
        return
    st.markdown(
        theme.data_tag("real" if result.kind == "real" else "synth"), unsafe_allow_html=True
    )
    st.caption(
        f"Analiz: {result.label} · apertür {result.params.aperture_radius} px, "
        f"annulus {result.params.annulus[0]}-{result.params.annulus[1]} px"
    )

    method = st.radio(
        "Algoritma",
        list(result.tables),
        horizontal=True,
        format_func=lambda m: theme.METHOD_LABELS[m],
    )
    table = result.tables[method]
    hide_suspects = st.toggle("Şüpheli artefaktları gizle", value=False)
    if hide_suspects:
        table = table[~table.artifact_suspect]
    if table.empty:
        st.warning("Bu ayarlarla gösterilecek aday yok.")
        return

    reliable = table[table.reliable]
    c1, c2, c3 = st.columns(3)
    c1.metric("Aday", len(table))
    c2.metric("Güvenilir ölçüm", len(reliable))
    c3.metric("Bayraklı ölçüm", len(table) - len(reliable))

    st.markdown("**Güvenilirlik bayrakları**")
    st.dataframe(
        [{"Bayrak": FLAG_LABELS[f], "Aday sayısı": int(table[f].sum())} for f in FLAG_COLUMNS],
        width="stretch",
        hide_index=True,
    )

    cols = [
        "id",
        "x",
        "y",
        "flux",
        "background",
        "peak_pixel",
        "rel_flux",
        "rel_mag",
        "reliable",
        *FLAG_COLUMNS,
        "artifact_suspect",
    ]
    view = table[cols].rename(
        columns={
            "x": "x (tam görüntü)",
            "y": "y (tam görüntü)",
            "flux": "akı",
            "background": "arka plan/piksel",
            "peak_pixel": "tepe piksel",
            "rel_flux": "göreli akı",
            "rel_mag": "göreli kadir",
            "reliable": "güvenilir",
        }
    )
    st.dataframe(view.round(4), width="stretch", hide_index=True)
    st.download_button(
        "CSV indir",
        table.to_csv(index=False).encode("utf-8"),
        file_name=f"stellix_photometry_{method}.csv",
        mime="text/csv",
    )

    if reliable.empty or reliable.rel_mag.dropna().empty:
        st.warning("Güvenilir ölçüm bulunmadığından grafikler çizilemedi.")
        return
    g1, g2 = st.columns(2)
    g1.plotly_chart(
        figures.histogram(
            reliable.rel_mag.dropna(),
            "Parlaklık dağılımı",
            "Göreli kadir (0 = en parlak güvenilir aday)",
            theme.METHOD_COLORS[method],
        ),
        width="stretch",
    )
    top = reliable[reliable.flux > 0].nlargest(10, "flux")
    g2.plotly_chart(figures.top_bar(top), width="stretch")
    st.caption(
        "Göreli kadir = −2,5·log10(akı / en parlak güvenilir adayın akısı); keyfî sıfır "
        "noktalıdır ve yalnızca pozitif akıda hesaplanır."
    )
