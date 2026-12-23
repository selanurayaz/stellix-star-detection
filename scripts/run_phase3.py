"""Phase 3 experiments: synthetic images and preprocessing on synthetic + real data.

Usage::

    python scripts/run_phase3.py

Outputs go to ``results/phase_03/``. The real MAST image is processed on a
cut-out (to bound memory); the original file is only read.
"""

import json
import time
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from stellix.image_io import (
    compute_display_limits,
    normalize_for_display,
    read_fits_image,
    save_preview,
)
from stellix.preprocessing import (
    median_filter_masked,
    morphological_open_close,
    preprocess_for_detection,
)
from stellix.synthetic import (
    NOISE_LEVELS,
    SyntheticConfig,
    generate_synthetic_image,
    save_synthetic,
)

OUT = Path("results/phase_03")
REAL_FILE = Path("data/raw/jbqj01020_drc.fits")
# Cut-out (rows, cols) that contains the ACS chip gap and a bright star.
CROP = (slice(1700, 2700), slice(100, 1100))


def save_set(
    name: str, image: np.ndarray, pre, median: np.ndarray, folder: Path, label: str
) -> None:
    """Save the individual result images and the comparison figure for one image."""
    folder.mkdir(parents=True, exist_ok=True)
    lim = compute_display_limits(image, "zscale", coverage_mask=pre.valid)
    sub_lim = compute_display_limits(pre.subtracted, "zscale", coverage_mask=pre.valid)
    panels = [
        ("original", normalize_for_display(image, lim, "asinh", pre.valid)),
        ("gaussian", normalize_for_display(pre.smoothed, lim, "asinh", pre.valid)),
        ("median", normalize_for_display(median, lim, "asinh", pre.valid)),
        ("background", normalize_for_display(pre.background, lim, "asinh", pre.valid)),
        (
            "background_subtracted",
            normalize_for_display(pre.subtracted, sub_lim, "linear", pre.valid),
        ),
        ("threshold", pre.threshold_mask.astype(np.float32)),
    ]
    for key, display in panels:
        save_preview(display, folder / f"{key}.png", f"{label}: {key}", dpi=100)
    fig = Figure(figsize=(15, 10), dpi=100)
    FigureCanvasAgg(fig)
    for ax, (key, display) in zip(fig.subplots(2, 3).ravel(), panels, strict=True):
        ax.imshow(display, cmap="gray", origin="lower", vmin=0, vmax=1, interpolation="nearest")
        ax.set_title(key)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle(label)
    fig.tight_layout()
    fig.savefig(folder / "comparison.png")


def process(
    name: str, image: np.ndarray, weight: np.ndarray | None, folder: Path, label: str
) -> dict:
    """Run the preprocessing pipeline on one image and return measured summary values."""
    t0 = time.perf_counter()
    pre = preprocess_for_detection(image, weight, gaussian_sigma=1.5, box_size=64, n_sigma=5.0)
    median = median_filter_masked(image, 3, pre.valid)
    seconds = time.perf_counter() - t0
    cleaned = morphological_open_close(pre.threshold_mask, open_iterations=1)
    save_set(name, image, pre, median, folder, label)
    return {
        "shape": list(image.shape),
        "valid_pixels": int(pre.valid.sum()),
        "invalid_pixels": int((~pre.valid).sum()),
        "background_median": float(np.median(pre.background[pre.valid])),
        "noise_sigma_of_smoothed_subtracted": pre.noise,
        "threshold_5sigma_pixels": int(pre.threshold_mask.sum()),
        "threshold_after_opening_pixels": int(cleaned.sum()),
        "threshold_pixels_outside_valid": int((pre.threshold_mask & ~pre.valid).sum()),
        "seconds": round(seconds, 2),
    }


def main() -> None:
    """Run all Phase 3 experiments and write ``summary.json``."""
    summary: dict = {"synthetic": {}, "real": {}}
    for level, sigma in NOISE_LEVELS.items():
        cfg = SyntheticConfig(gaussian_sigma=sigma, seed=2024)
        res = generate_synthetic_image(cfg)
        save_synthetic(res, OUT / "synthetic", f"synthetic_{level}")
        info = process(
            level,
            res.image,
            None,
            OUT / "synthetic" / f"preprocessing_{level}",
            f"SYNTHETIC {level} noise",
        )
        info["true_background_noise_per_pixel"] = cfg.background_noise
        info["n_true_stars"] = len(res.truth)
        summary["synthetic"][level] = info
        print("synthetic", level, info)

    if REAL_FILE.exists():
        sci = read_fits_image(REAL_FILE)
        wht = read_fits_image(REAL_FILE, "WHT")
        crop, wcrop = np.array(sci.data[CROP]), np.array(wht.data[CROP])
        before = crop.copy()
        info = process("real", crop, wcrop, OUT / "real_m4", "HST/ACS M4 F606W cut-out (real data)")
        info["crop_rows_cols"] = [[s.start, s.stop] for s in CROP]
        info["original_unchanged"] = bool(np.array_equal(crop, before, equal_nan=True))
        info["valid_mask_basis"] = "finite SCI and WHT > 0"
        summary["real"] = info
        print("real", info)
    else:
        print(f"{REAL_FILE} not found; real-data experiment skipped.")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
