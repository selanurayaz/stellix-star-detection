"""Algoritma Karşılaştırması page (reads saved experiment results only)."""

import streamlit as st

from stellix.ui import figures, services, theme


def _mean_std_table(summary):
    out = (
        summary[["level", "method"]].rename(columns={"level": "Gürültü", "method": "Yöntem"}).copy()
    )
    labels = {
        "precision": "Precision",
        "recall": "Recall",
        "f1": "F1",
        "pos_rmse": "Konum RMSE [px]",
        "phot_mae": "Foto. MAE [e⁻]",
        "phot_rmse": "Foto. RMSE [e⁻]",
        "flux_abs_rel_err_pct_mean": "|Göreli akı hatası| [%]",
        "detect_seconds": "Tespit [s]",
        "total_seconds": "Ön işleme + tespit [s]",
    }
    for key, label in labels.items():
        out[label] = [
            f"{m:.4g} ± {s:.2g}"
            for m, s in zip(summary[f"{key}_mean"], summary[f"{key}_std"], strict=True)
        ]
    out["Seed sayısı"] = summary["n_runs"]
    return out


def render() -> None:
    """Render the benchmark comparison page."""
    theme.header(
        "Algoritma Karşılaştırması",
        "Sentetik görüntülerde, her gürültü seviyesinde çok sayıda seed ile elde edilen kayıtlı "
        "deney sonuçları (ortalama ± standart sapma).",
        tag="synth",
    )
    results = services.load_results()
    if results is None:
        st.warning(f"Deney sonuçları bulunamadı ({services.results_dir()}).")
        st.markdown("Sonuçları üretmek için proje kökünde (sanal ortam etkinken) çalıştırın:")
        st.code("python scripts/run_evaluation.py", language="bash")
        return
    summary, runs = results["summary"], results["runs"]
    n = int(summary.n_runs.iloc[0])
    st.caption(
        f"Her seviyede {n} farklı random seed; iki algoritma aynı görüntüleri aldı ve "
        "parametreler sonuçlara göre ayarlanmadı."
    )

    tabs = st.tabs(["Precision / Recall / F1", "Konum ve fotometri", "Çalışma süresi", "Tablolar"])
    with tabs[0]:
        c = st.columns(3)
        for col, (m, label) in zip(
            c, (("precision", "Precision"), ("recall", "Recall"), ("f1", "F1-score")), strict=True
        ):
            col.plotly_chart(figures.method_bars(summary, m, label, label), width="stretch")
        st.plotly_chart(figures.noise_lines(summary), width="stretch")
    with tabs[1]:
        c = st.columns(2)
        c[0].plotly_chart(
            figures.method_bars(summary, "pos_rmse", "Piksel", "Konum RMSE"), width="stretch"
        )
        c[1].plotly_chart(
            figures.method_bars(
                summary, "flux_abs_rel_err_pct_mean", "%", "Ortalama |göreli akı hatası|"
            ),
            width="stretch",
        )
        c = st.columns(2)
        c[0].plotly_chart(
            figures.method_bars(summary, "phot_mae", "e⁻", "Fotometrik MAE"), width="stretch"
        )
        c[1].plotly_chart(
            figures.method_bars(summary, "phot_rmse", "e⁻", "Fotometrik RMSE"), width="stretch"
        )
        st.caption(
            "Fotometrik hatalar eşleşen ve güvenilir ölçümlü yıldızlarda hesaplanır; "
            "dışarıda kalanlar `runs.csv` içindeki `phot_n_excluded` sütunundadır."
        )
    with tabs[2]:
        c = st.columns(2)
        c[0].plotly_chart(
            figures.method_bars(
                summary, "detect_seconds", "saniye (log)", "Yalnızca tespit", log=True
            ),
            width="stretch",
        )
        c[1].plotly_chart(
            figures.method_bars(
                summary, "total_seconds", "saniye (log)", "Ön işleme dahil toplam", log=True
            ),
            width="stretch",
        )
        st.caption("Süreler tekrarlı ölçümlerin medyanıdır; ön işleme iki yöntem için ortaktır.")
    with tabs[3]:
        st.markdown("**Özet (ortalama ± std)**")
        st.dataframe(_mean_std_table(summary), width="stretch", hide_index=True)
        st.download_button(
            "Özet CSV indir",
            summary.to_csv(index=False).encode("utf-8"),
            file_name="stellix_summary.csv",
            mime="text/csv",
        )
        with st.expander("Deney bazlı tablo (her seed)"):
            st.dataframe(runs.round(4), width="stretch", hide_index=True)
        st.download_button(
            "Deney tablosu CSV indir",
            runs.to_csv(index=False).encode("utf-8"),
            file_name="stellix_runs.csv",
            mime="text/csv",
        )

    info = (results["info"] or {}).get("real_m4")
    st.divider()
    st.markdown(theme.data_tag("real"), unsafe_allow_html=True)
    st.subheader("Gerçek M4 görüntüsü")
    st.info(
        "Gerçek M4 görüntüsü için referans katalog bulunmadığından Precision, Recall veya "
        "F1-score hesaplanmaz. Aşağıdaki sayılar yalnızca yıldız adayı sayısıdır."
    )
    if info:
        st.dataframe(
            [
                {
                    "Yöntem": theme.METHOD_LABELS[m],
                    "Aday (önce)": v["candidates_before"],
                    "Şüpheli artefakt": v["suspect_artifacts"],
                    "Aday (sonra)": v["candidates_after"],
                    "Tespit [s]": v["detect_seconds"],
                }
                for m, v in info["methods"].items()
            ],
            width="stretch",
            hide_index=True,
        )
        st.caption(
            "Artefakt filtresi gerçek yıldızları da işaretleyebilir; doğruluk artışı iddia edilmez."
        )
