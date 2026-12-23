"""STELLIX visual theme: palette, page CSS and the dark Plotly style."""

import plotly.graph_objects as go
import streamlit as st

BG = "#080D1C"
PANEL = "#121B30"
PRIMARY = "#A78BFA"
SECONDARY = "#60A5FA"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"
GRID = "#26324D"

METHOD_COLORS = {"opencv": PRIMARY, "dao": SECONDARY}
METHOD_LABELS = {"opencv": "OpenCV", "dao": "DAOStarFinder"}
# Purple and blue have nearly equal lightness, so methods also differ by marker symbol / pattern.
METHOD_SYMBOLS = {"opencv": "circle-open", "dao": "diamond-open"}
METHOD_PATTERNS = {"opencv": "", "dao": "/"}
STATUS_COLORS = {"tp": "#34D399", "fp": "#F87171", "fn": "#FBBF24"}

_CSS = f"""
<style>
#MainMenu, footer {{visibility: hidden;}}
.block-container {{padding-top: 2.2rem; max-width: 1280px;}}
[data-testid="stSidebar"] {{background: {PANEL}; border-right: 1px solid {GRID};}}
h1, h2, h3 {{letter-spacing: 0.01em; font-weight: 600;}}
.stellix-brand {{display:flex; align-items:center; gap:.6rem; margin-bottom:.2rem;}}
.stellix-brand span {{font-size:1.5rem; font-weight:700; letter-spacing:.32em; color:{TEXT};}}
.stellix-sub {{color:{MUTED}; font-size:.85rem; margin-bottom:1rem;}}
.stellix-title {{font-size:1.9rem; font-weight:650; margin:0;}}
.stellix-lead {{color:{MUTED}; margin:.2rem 0 1.4rem 0;}}
.stellix-card {{background:{PANEL}; border:1px solid {GRID}; border-radius:10px;
  padding:1rem 1.2rem; margin-bottom:1rem;}}
.stellix-tag {{display:inline-block; padding:.05rem .55rem; border-radius:999px; font-size:.72rem;
  border:1px solid {GRID}; color:{MUTED}; margin-right:.4rem;}}
.stellix-tag.real {{border-color:{SECONDARY}; color:{SECONDARY};}}
.stellix-tag.synth {{border-color:{PRIMARY}; color:{PRIMARY};}}
[data-testid="stMetric"] {{background:{PANEL}; border:1px solid {GRID}; border-radius:10px;
  padding:.7rem 1rem;}}
[data-testid="stMetricLabel"] {{color:{MUTED};}}
.stButton button, .stFormSubmitButton button, .stDownloadButton button {{border-radius:8px;}}
</style>
"""

_LOGO = (
    f'<svg width="30" height="30" viewBox="0 0 32 32" fill="none">'
    f'<path d="M16 2 L18.4 13.6 L30 16 L18.4 18.4 L16 30 L13.6 18.4 L2 16 L13.6 13.6 Z" '
    f'fill="{PRIMARY}"/><circle cx="16" cy="16" r="2.2" fill="{BG}"/></svg>'
)


def apply_theme() -> None:
    """Inject the page CSS (call once per run, after ``st.set_page_config``)."""
    st.markdown(_CSS, unsafe_allow_html=True)


def sidebar_brand() -> None:
    """Render the STELLIX brand mark in the sidebar."""
    st.markdown(
        f'<div class="stellix-brand">{_LOGO}<span>STELLIX</span></div>'
        '<div class="stellix-sub">Astronomik görüntülerde yıldız tespiti</div>',
        unsafe_allow_html=True,
    )


def header(title: str, lead: str = "", tag: str | None = None) -> None:
    """Render a page title with an optional lead sentence and data-origin tag."""
    st.markdown(f'<p class="stellix-title">{title}</p>', unsafe_allow_html=True)
    if lead:
        st.markdown(f'<p class="stellix-lead">{lead}</p>', unsafe_allow_html=True)
    if tag:
        st.markdown(data_tag(tag), unsafe_allow_html=True)


def data_tag(kind: str) -> str:
    """Return an HTML badge marking data as ``real`` (MAST) or ``synth`` (synthetic)."""
    if kind == "real":
        return '<span class="stellix-tag real">GERÇEK VERİ · MAST HST/ACS</span>'
    return '<span class="stellix-tag synth">SENTETİK VERİ · gerçek teleskop verisi değildir</span>'


def card(html: str) -> None:
    """Render a panel card with raw HTML content."""
    st.markdown(f'<div class="stellix-card">{html}</div>', unsafe_allow_html=True)


def style_figure(fig: go.Figure, title: str | None = None, height: int = 420) -> go.Figure:
    """Apply the dark STELLIX style to a Plotly figure."""
    fig.update_layout(
        title={"text": title, "font": {"size": 14, "color": TEXT}} if title else None,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font={"color": TEXT, "size": 12},
        height=height,
        margin={"l": 55, "r": 20, "t": 50 if title else 20, "b": 50},
        legend={"font": {"color": MUTED}, "bgcolor": "rgba(0,0,0,0)"},
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont={"color": MUTED})
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont={"color": MUTED})
    return fig
