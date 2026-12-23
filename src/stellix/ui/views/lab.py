"""Sentetik Laboratuvar page."""

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from stellix.evaluation import evaluate_detection
from stellix.synthetic import (
    NOISE_LEVELS,
    SyntheticConfig,
    SyntheticImage,
    generate_synthetic_image,
)
from stellix.ui import figures, pipeline, theme

LEVEL_NAMES = {"Düşük": "low", "Orta": "medium", "Yüksek": "high"}


@dataclass
class LabRun:
    """One synthetic laboratory run."""

    synthetic: SyntheticImage
    result: pipeline.AnalysisResult
    evaluations: dict


def _form() -> dict | None:
    with st.form("lab_form"):
        c1, c2, c3 = st.columns(3)
        n_stars = c1.slider("Yıldız sayısı", 5, 500, 100, 5)
        size = c2.select_slider("Görüntü boyutu", [128, 256, 512, 768, 1024], value=512)
        fwhm = c3.slider("FWHM [piksel]", 2.0, 6.0, 3.0, 0.1)
        c4, c5, c6 = st.columns(3)
        level = c4.selectbox("Gürültü seviyesi", [*LEVEL_NAMES, "Özel"], index=1)
        custom = c5.slider("Özel Gaussian σ [e⁻] (yalnızca 'Özel')", 0.0, 60.0, 8.0, 0.5)
        seed = c6.number_input("Random seed", 0, 10_000_000, 2024)
        n_sigma = st.slider("Tespit sigma eşiği", 2.0, 10.0, 5.0, 0.5)
        submitted = st.form_submit_button("Üret ve algoritmaları çalıştır", type="primary")
    if not submitted:
        return None
    sigma = custom if level == "Özel" else NOISE_LEVELS[LEVEL_NAMES[level]]
    return {
        "n_stars": n_stars,
        "size": size,
        "fwhm": fwhm,
        "sigma": sigma,
        "seed": int(seed),
        "n_sigma": n_sigma,
    }


def _run(p: dict) -> LabRun:
    cfg = SyntheticConfig(
        shape=(p["size"], p["size"]),
        n_stars=p["n_stars"],
        fwhm=p["fwhm"],
        gaussian_sigma=p["sigma"],
        seed=p["seed"],
    )
    synthetic = generate_synthetic_image(cfg)
    ap, annulus = pipeline.default_apertures(p["fwhm"])
    params = pipeline.AnalysisParams(
        n_sigma=p["n_sigma"],
        fwhm=p["fwhm"],
        gaussian_sigma=p["fwhm"] / 2.0,
        aperture_radius=ap,
        annulus=annulus,
    )
    result = pipeline.analyze(
        synthetic.image, None, (0, 0), params, "Sentetik laboratuvar", "synthetic", preview_max=1024
    )
    evaluations = {m: evaluate_detection(synthetic.truth, t) for m, t in result.tables.items()}
    return LabRun(synthetic, result, evaluations)


def _metrics_table(run: LabRun) -> pd.DataFrame:
    rows = []
    for method, ev in run.evaluations.items():
        m = ev.metrics
        rows.append(
            {
                "Algoritma": theme.METHOD_LABELS[method],
                "TP": m["tp"],
                "FP": m["fp"],
                "FN": m["fn"],
                "Precision": m["precision"],
                "Recall": m["recall"],
                "F1": m["f1"],
                "Konum RMSE [px]": m["pos_rmse"],
                "Foto. MAE [e⁻]": m["phot_mae"],
                "Göreli akı hatası [%]": m["flux_abs_rel_err_pct_mean"],
                "Foto. dışı bırakılan": m["phot_n_excluded"],
                "Tespit [ms]": 1000 * run.result.timings[method],
                "Ön işleme + tespit [s]": run.result.timings["preprocess"]
                + run.result.timings[method],
            }
        )
    return pd.DataFrame(rows)


def render() -> None:
    """Render the synthetic laboratory."""
    theme.header(
        "Sentetik Laboratuvar",
        "Gerçek konum ve akıları bilinen yapay yıldız alanları üretin, iki algoritmayı "
        "çalıştırın ve sonuçları ground truth ile karşılaştırın.",
        tag="synth",
    )
    params = _form()
    if params is not None:
        try:
            with st.spinner("Görüntü üretiliyor ve analiz ediliyor..."):
                st.session_state["lab"] = _run(params)
        except ValueError as exc:
            st.error(f"Çalıştırma başarısız: {exc}")
    run: LabRun | None = st.session_state.get("lab")
    if run is None:
        st.info("Parametreleri seçip 'Üret ve algoritmaları çalıştır' düğmesine basın.")
        return

    truth = run.synthetic.truth
    st.caption(
        f"{len(truth)} gerçek yıldız · eşleştirme toleransı 2 piksel (bire bir). "
        "TP: daire, FP: çarpı, FN: kare."
    )
    tab_img, tab_metrics, tab_truth = st.tabs(
        ["Tespit ve ground truth", "Metrikler", "Ground truth tablosu"]
    )
    with tab_img:
        show_truth = st.toggle("Gerçek yıldız konumlarını göster", value=False)
        base = run.result.stages["Orijinal"]
        cols = st.columns(len(run.evaluations))
        for col, (method, ev) in zip(cols, run.evaluations.items(), strict=True):
            fig = figures.image_figure(base, (0, 0), run.result.stride, theme.METHOD_LABELS[method])
            fig.update_layout(height=480, legend={"orientation": "h", "y": -0.12})
            if show_truth:
                fig.add_scatter(
                    x=truth.x,
                    y=truth.y,
                    mode="markers",
                    name="Gerçek konum",
                    marker={
                        "symbol": "cross-thin",
                        "size": 7,
                        "color": theme.TEXT,
                        "line": {"width": 1},
                    },
                )
            figures.add_truth_classes(fig, truth, run.result.tables[method], ev)
            col.plotly_chart(fig, width="stretch")
    with tab_metrics:
        table = _metrics_table(run)
        st.dataframe(table.round(4), width="stretch", hide_index=True)
        st.caption(
            "Fotometrik hatalar yalnızca eşleşen ve güvenilir ölçümü olan yıldızlar "
            "üzerinden hesaplanır; dışarıda kalan sayısı tabloda belirtilir."
        )
        st.download_button(
            "Metrikleri CSV indir",
            table.to_csv(index=False).encode("utf-8"),
            file_name="stellix_lab_metrics.csv",
            mime="text/csv",
        )
    with tab_truth:
        st.dataframe(truth.round(3), width="stretch", hide_index=True)
        st.download_button(
            "Ground truth CSV indir",
            truth.to_csv(index=False).encode("utf-8"),
            file_name="stellix_lab_truth.csv",
            mime="text/csv",
        )
