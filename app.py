"""STELLIX Streamlit application entry point (``streamlit run app.py``)."""

import streamlit as st

from stellix.ui import theme
from stellix.ui.views import about, analysis, comparison, lab, overview, photometry

PAGES = {
    "Genel Bakış": overview.render,
    "Görüntü Analizi": analysis.render,
    "Fotometrik Analiz": photometry.render,
    "Sentetik Laboratuvar": lab.render,
    "Algoritma Karşılaştırması": comparison.render,
    "Proje Hakkında": about.render,
}


def main() -> None:
    """Configure the page, draw the sidebar navigation and render the chosen page."""
    st.set_page_config(page_title="STELLIX", layout="wide", initial_sidebar_state="expanded")
    theme.apply_theme()
    with st.sidebar:
        theme.sidebar_brand()
        page = st.radio("Sayfa", list(PAGES), key="page", label_visibility="collapsed")
    PAGES[page]()


main()
