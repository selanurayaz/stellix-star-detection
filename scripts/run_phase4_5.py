"""Phase 4-5 experiments: OpenCV vs DAOStarFinder detection and aperture photometry.

Usage::

    python scripts/run_phase4_5.py

Runs both detectors on the three synthetic noise levels and on a cut-out of the
real MAST image. Outputs go to ``results/phase_04_05/``. Detections in the real
image are *star candidates*; their number is not an accuracy metric.
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.spatial import cKDTree

from stellix.detection import detect_stars_dao, detect_stars_opencv
from stellix.image_io import compute_display_limits, normalize_for_display, read_fits_image
from stellix.photometry import aperture_photometry
from stellix.preprocessing import preprocess_for_detection
from stellix.synthetic import NOISE_LEVELS, SyntheticConfig, generate_synthetic_image

OUT = Path("results/phase_04_05")
REAL_FILE = Path("data/raw/jbqj01020_drc.fits")
CROP = (slice(1700, 2700), slice(100, 1100))  # (rows, cols) of the full image
COLORS = {"opencv": "#d95f02", "dao": "#1b9e77"}


def new_figure(width: float, height: float, dpi: int = 110) -> Figure:
    """Create a matplotlib figure that is rendered without pyplot."""
    fig = Figure(figsize=(width, height), dpi=dpi)
    FigureCanvasAgg(fig)
    return fig


def draw_overlay(ax, display: np.ndarray, table: pd.DataFrame, method: str, title: str) -> None:
    """Draw detections (local coordinates) over a display image."""
    ax.imshow(display, cmap="gray", origin="lower", vmin=0, vmax=1, interpolation="nearest")
    ax.scatter(
        table.x_local,
        table.y_local,
        s=28,
        facecolors="none",
        edgecolors=COLORS[method],
        linewidths=0.7,
    )
    ax.set_title(f"{title}: {len(table)} candidates")
    ax.set_xticks([])
    ax.set_yticks([])


def run_dataset(
    name: str,
    image: np.ndarray,
    weight,
    origin: tuple[int, int],
    fwhm: float,
    ap: float,
    annulus: tuple[float, float],
    label: str,
    truth=None,
) -> dict:
    """Detect with both algorithms, measure photometry, and write all outputs for one image."""
    t0 = time.perf_counter()
    pre = preprocess_for_detection(image, weight, gaussian_sigma=fwhm / 2.0, box_size=64)
    t_pre = time.perf_counter() - t0
    results = {
        "opencv": detect_stars_opencv(pre, origin=origin),
        "dao": detect_stars_dao(pre, fwhm=fwhm, origin=origin),
    }
    summary: dict = {
        "label": label,
        "shape": list(image.shape),
        "origin_row_col": list(origin),
        "preprocess_seconds": round(t_pre, 3),
        "fwhm_used": fwhm,
        "aperture_radius": ap,
        "annulus_radii": list(annulus),
        "methods": {},
    }
    tables = {}
    for method, res in results.items():
        tab = res.table
        phot = aperture_photometry(image, tab.x_local, tab.y_local, pre.valid, ap, annulus)
        full = pd.concat([tab, phot], axis=1)
        full.to_csv(OUT / f"{name}_{method}.csv", index=False)
        tables[method] = full
        info = {
            "n_candidates": len(tab),
            "detect_seconds": round(res.seconds, 3),
            "n_reliable_photometry": int(phot.reliable.sum()),
            "flag_counts": {c: int(phot[c].sum()) for c in phot.columns if c.startswith("flag_")},
        }
        if truth is not None and len(tab):
            dist, idx = cKDTree(tab[["x", "y"]].to_numpy()).query(truth[["x", "y"]].to_numpy())
            ok = dist < 2.0
            ratio = full.flux.to_numpy()[idx[ok]] / truth.flux.to_numpy()[ok]
            info["photometry_check_vs_truth"] = {
                "n_truth_stars_within_2px": int(ok.sum()),
                "median_measured_over_true_flux": float(np.nanmedian(ratio)),
            }
        summary["methods"][method] = info

    # Figures: use the original image only for display, with a separate normalised copy.
    lim = compute_display_limits(image, "zscale", coverage_mask=pre.valid)
    display = normalize_for_display(image, lim, "asinh", pre.valid)
    for method, tab in tables.items():
        fig = new_figure(8, 8)
        draw_overlay(fig.add_subplot(111), display, tab, method, f"{label} - {method}")
        fig.tight_layout()
        fig.savefig(OUT / f"{name}_{method}.png")
    fig = new_figure(16, 8)
    for ax, (method, tab) in zip(fig.subplots(1, 2), tables.items(), strict=True):
        draw_overlay(ax, display, tab, method, method.upper())
    fig.suptitle(label)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}_comparison.png")

    fig = new_figure(8, 5)
    ax = fig.add_subplot(111)
    for method, tab in tables.items():
        mags = tab.loc[tab.reliable, "rel_mag"].dropna()
        ax.hist(
            mags,
            bins=30,
            histtype="step",
            linewidth=1.8,
            color=COLORS[method],
            label=f"{method} (n={len(mags)})",
        )
    ax.set_xlabel("Relative instrumental magnitude (0 = brightest reliable source)")
    ax.set_ylabel("Number of candidates")
    ax.set_title(f"{label}: brightness distribution (reliable photometry only)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / f"{name}_brightness_hist.png")

    top = tables["opencv"].query("reliable").nlargest(10, "flux")
    fig = new_figure(9, 5)
    ax = fig.add_subplot(111)
    ax.bar(range(len(top)), top.flux, color=COLORS["opencv"])
    ax.set_xticks(range(len(top)))
    ax.set_xticklabels(
        [f"#{i}\n({x:.0f},{y:.0f})" for i, x, y in zip(top.id, top.x, top.y, strict=True)],
        fontsize=7,
    )
    ax.set_ylabel("Background-subtracted aperture flux (image units)")
    ax.set_title(f"{label}: 10 brightest OpenCV candidates (x, y in full-image pixels)")
    fig.tight_layout()
    fig.savefig(OUT / f"{name}_top10.png")
    return summary


def main() -> None:
    """Run all experiments and write ``summary.json``."""
    OUT.mkdir(parents=True, exist_ok=True)
    summary: dict = {"note": "Detections in real data are star candidates, not an accuracy metric."}
    for level, sigma in NOISE_LEVELS.items():
        cfg = SyntheticConfig(gaussian_sigma=sigma, seed=2024)
        res = generate_synthetic_image(cfg)
        name = f"synthetic_{level}"
        summary[name] = run_dataset(
            name,
            res.image,
            None,
            (0, 0),
            3.0,
            6.0,
            (9.0, 14.0),
            f"SYNTHETIC {level} noise",
            truth=res.truth,
        )
        summary[name]["n_true_stars"] = len(res.truth)
        print(name, json.dumps(summary[name]["methods"]))
    if REAL_FILE.exists():
        sci = read_fits_image(REAL_FILE)
        wht = read_fits_image(REAL_FILE, "WHT")
        image, weight = np.array(sci.data[CROP]), np.array(wht.data[CROP])
        origin = (CROP[0].start, CROP[1].start)
        summary["real_m4"] = run_dataset(
            "real_m4",
            image,
            weight,
            origin,
            2.5,
            3.0,
            (5.0, 8.0),
            "HST/ACS M4 F606W cut-out (real)",
        )
        summary["real_m4"]["assumptions"] = (
            "FWHM=2.5 px and aperture 3 px are assumed values, not measured; no saturation "
            "level is known for this drizzled product, so flag_saturated is not evaluated."
        )
        print("real_m4", json.dumps(summary["real_m4"]["methods"]))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
