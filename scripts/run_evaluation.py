"""Phase 6: evaluate both detectors on synthetic images and compare them on real M4 data.

Usage::

    python scripts/run_evaluation.py

Writes everything to ``results/evaluation/`` (CSV/JSON for later reuse, e.g. by
a Streamlit page, plus figures). No Precision/Recall/F1 is computed for the
real image because no reference catalogue exists.
"""

import json
import time
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from stellix.detection import detect_stars_dao, detect_stars_opencv, flag_artifact_candidates
from stellix.evaluation import run_single, run_synthetic_experiments, summarize_runs
from stellix.evaluation.plots import COLORS, plot_all_summaries, plot_tp_fp_fn
from stellix.image_io import compute_display_limits, normalize_for_display, read_fits_image
from stellix.photometry import aperture_photometry
from stellix.preprocessing import preprocess_for_detection

OUT = Path("results/evaluation")
SEEDS = tuple(range(100, 110))
REAL_FILE = Path("data/raw/jbqj01020_drc.fits")
CROP = (slice(1700, 2700), slice(100, 1100))
BRIGHT_SIGMA = 2000.0  # artefact sources: candidates with peak >= 2000 x noise (a priori choice)


def fig_of(w: float, h: float) -> Figure:
    """Create a pyplot-free figure."""
    fig = Figure(figsize=(w, h), dpi=110)
    FigureCanvasAgg(fig)
    return fig


def synthetic_part() -> dict:
    """Run the repeated synthetic experiments and write tables and figures."""
    runs = run_synthetic_experiments(seeds=SEEDS, n_timing_repeats=3)
    summary = summarize_runs(runs)
    runs.to_csv(OUT / "runs.csv", index=False)
    summary.to_csv(OUT / "summary.csv", index=False)
    (OUT / "summary.json").write_text(
        json.dumps(summary.to_dict(orient="records"), indent=2), encoding="utf-8"
    )
    plot_all_summaries(summary, OUT)

    run = run_single("medium", SEEDS[0], n_timing_repeats=1)
    image = run.synthetic.image
    display = normalize_for_display(image, stretch="asinh")
    fig = fig_of(16, 8)
    for ax, method in zip(fig.subplots(1, 2), ("opencv", "dao"), strict=True):
        plot_tp_fp_fn(
            display,
            run.synthetic.truth,
            run.tables[method],
            run.evaluations[method],
            ax,
            f"{method.upper()} (medium noise, seed {SEEDS[0]})",
        )
    fig.suptitle("SYNTHETIC image: TP (green), FP (red x), FN (blue square); tolerance 2 px")
    fig.tight_layout()
    fig.savefig(OUT / "tp_fp_fn_medium.png")
    return {"runs": len(runs), "seeds": list(SEEDS)}


def real_part() -> dict:
    """Compare both detectors on the real cut-out, before/after artefact flagging."""
    sci, wht = read_fits_image(REAL_FILE), read_fits_image(REAL_FILE, "WHT")
    image, weight = np.array(sci.data[CROP]), np.array(wht.data[CROP])
    origin = (CROP[0].start, CROP[1].start)
    t0 = time.perf_counter()
    pre = preprocess_for_detection(image, weight, gaussian_sigma=1.25, box_size=64)
    pre_seconds = time.perf_counter() - t0
    results = {
        "opencv": detect_stars_opencv(pre, origin=origin),
        "dao": detect_stars_dao(pre, fwhm=2.5, origin=origin),
    }
    bright = BRIGHT_SIGMA * pre.noise
    display = normalize_for_display(
        image, compute_display_limits(image, "zscale", coverage_mask=pre.valid), "asinh", pre.valid
    )
    info: dict = {
        "crop_origin_row_col": list(origin),
        "preprocess_seconds": round(pre_seconds, 3),
        "bright_peak_threshold": bright,
        "methods": {},
        "note": "No reference catalogue: counts are star candidates, not accuracy.",
    }
    fig = fig_of(16, 16)
    axes = fig.subplots(2, 2)
    for row, (method, res) in enumerate(results.items()):
        tab = res.table
        phot = aperture_photometry(image, tab.x_local, tab.y_local, pre.valid, 3.0, (5.0, 8.0))
        flagged = flag_artifact_candidates(tab.join(phot), bright)
        flagged.to_csv(OUT / f"real_m4_candidates_{method}.csv", index=False)
        sus = flagged.artifact_suspect
        info["methods"][method] = {
            "candidates_before": len(flagged),
            "suspect_artifacts": int(sus.sum()),
            "candidates_after": int((~sus).sum()),
            "detect_seconds": round(res.seconds, 3),
        }
        for col, (data, title) in enumerate(((flagged, "before"), (flagged[~sus], "after"))):
            ax = axes[row, col]
            ax.imshow(display, cmap="gray", origin="lower", vmin=0, vmax=1)
            ax.scatter(
                data.x_local,
                data.y_local,
                s=26,
                facecolors="none",
                edgecolors=COLORS[method],
                linewidths=0.7,
            )
            if col == 0:
                ax.scatter(
                    flagged[sus].x_local,
                    flagged[sus].y_local,
                    s=26,
                    marker="x",
                    color="#00bfff",
                    linewidths=0.8,
                )
            ax.set_title(
                f"{method.upper()} {title} artefact filter: {len(data)} candidates"
                + (" (blue x = suspect)" if col == 0 else ""),
                fontsize=9,
            )
            ax.set_xticks([])
            ax.set_yticks([])
    fig.suptitle("Real HST/ACS M4 cut-out: star candidates; filter may also remove real stars")
    fig.tight_layout()
    fig.savefig(OUT / "real_m4_comparison.png")
    return info


def main() -> None:
    """Run the full Phase 6 evaluation."""
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"synthetic": synthetic_part()}
    if REAL_FILE.exists():
        result["real_m4"] = real_part()
    (OUT / "real_and_run_info.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
