"""Plots of evaluation summaries (functions take the DataFrames from ``experiments``)."""

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

COLORS = {"opencv": "#d95f02", "dao": "#1b9e77"}
LEVEL_ORDER = ("low", "medium", "high")


def _figure(width: float, height: float) -> Figure:
    fig = Figure(figsize=(width, height), dpi=110)
    FigureCanvasAgg(fig)
    return fig


def _grouped_bars(ax, summary: pd.DataFrame, metric: str, ylabel: str, log: bool = False) -> None:
    """Draw mean +- std bars of ``metric`` for each noise level and method."""
    width = 0.38
    for k, method in enumerate(COLORS):
        rows = summary[summary.method == method].set_index("level").reindex(LEVEL_ORDER)
        pos = np.arange(len(LEVEL_ORDER)) + (k - 0.5) * width
        ax.bar(
            pos,
            rows[f"{metric}_mean"],
            width,
            yerr=rows[f"{metric}_std"],
            capsize=3,
            color=COLORS[method],
            label=method,
        )
    ax.set_xticks(range(len(LEVEL_ORDER)), LEVEL_ORDER)
    ax.set_xlabel("Noise level")
    ax.set_ylabel(ylabel)
    if log:
        ax.set_yscale("log")


def _multi_panel(
    summary: pd.DataFrame, panels: list[tuple[str, str, bool]], title: str, path: Path
) -> Path:
    fig = _figure(5 * len(panels), 4.2)
    for ax, (metric, label, log) in zip(fig.subplots(1, len(panels)), panels, strict=True):
        _grouped_bars(ax, summary, metric, label, log)
    fig.axes[0].legend()
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path)
    return path


def plot_all_summaries(summary: pd.DataFrame, out_dir: Path) -> list[Path]:
    """Write the summary charts (P/R/F1, noise dependence, runtime, photometry, position)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    n = int(summary.n_runs.iloc[0])
    note = f"mean +- std over {n} seeds per noise level (synthetic images)"
    paths = [
        _multi_panel(
            summary,
            [
                ("precision", "Precision", False),
                ("recall", "Recall", False),
                ("f1", "F1-score", False),
            ],
            f"Detection quality: {note}",
            out_dir / "precision_recall_f1.png",
        ),
        _multi_panel(
            summary,
            [
                ("detect_seconds", "Detection time [s]", True),
                ("total_seconds", "Preprocessing + detection time [s]", True),
            ],
            f"Runtime (median of repeats): {note}",
            out_dir / "runtime.png",
        ),
        _multi_panel(
            summary,
            [
                ("phot_mae", "Photometric MAE [e-]", False),
                ("phot_rmse", "Photometric RMSE [e-]", False),
                ("flux_abs_rel_err_pct_mean", "Mean |relative flux error| [%]", False),
            ],
            f"Photometric error (matched, reliable stars): {note}",
            out_dir / "photometric_error.png",
        ),
        _multi_panel(
            summary,
            [
                ("pos_mean_err", "Mean position error [px]", False),
                ("pos_rmse", "Position RMSE [px]", False),
            ],
            f"Position error (matched stars): {note}",
            out_dir / "position_error.png",
        ),
    ]
    fig = _figure(8, 5)
    ax = fig.add_subplot(111)
    for method, color in COLORS.items():
        for metric, style in (("f1", "-"), ("recall", "--"), ("precision", ":")):
            rows = summary[summary.method == method].sort_values("noise_sigma")
            ax.errorbar(
                rows.noise_sigma,
                rows[f"{metric}_mean"],
                rows[f"{metric}_std"],
                color=color,
                linestyle=style,
                marker="o",
                capsize=3,
                label=f"{method} {metric}",
            )
    ax.set_xlabel("Gaussian noise sigma [e-] (low / medium / high)")
    ax.set_ylabel("Score")
    ax.set_title(f"Performance vs noise level: {note}", fontsize=9)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    path = out_dir / "performance_by_noise.png"
    fig.savefig(path)
    return [*paths, path]


def plot_tp_fp_fn(
    image_display: np.ndarray,
    truth: pd.DataFrame,
    detections: pd.DataFrame,
    evaluation,
    ax,
    title: str,
) -> None:
    """Draw TP (green), FP (red x) and FN (blue square) markers on a display image."""
    ax.imshow(image_display, cmap="gray", origin="lower", vmin=0, vmax=1, interpolation="nearest")
    tp_det = detections[detections.id.isin(evaluation.matches.det_id)]
    fp_det = detections[detections.id.isin(evaluation.false_positive_ids)]
    fn_tr = truth[truth.id.isin(evaluation.false_negative_ids)]
    ax.scatter(
        tp_det.x,
        tp_det.y,
        s=60,
        facecolors="none",
        edgecolors="#33cc33",
        linewidths=1,
        label=f"TP ({len(tp_det)})",
    )
    ax.scatter(
        fp_det.x,
        fp_det.y,
        s=50,
        marker="x",
        color="#ff3333",
        linewidths=1.2,
        label=f"FP ({len(fp_det)})",
    )
    ax.scatter(
        fn_tr.x,
        fn_tr.y,
        s=90,
        marker="s",
        facecolors="none",
        edgecolors="#3399ff",
        linewidths=1.2,
        label=f"FN ({len(fn_tr)})",
    )
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=7)
    ax.set_xticks([])
    ax.set_yticks([])
