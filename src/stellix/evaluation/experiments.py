"""Repeated synthetic experiments comparing the OpenCV and DAOStarFinder detectors.

Both algorithms receive exactly the same images and keep fixed parameters
(chosen a priori, not tuned on the results): the shared preprocessing defaults,
a 5-sigma threshold, and the true PSF FWHM for DAOStarFinder.
"""

import time
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from stellix.detection import detect_stars_dao, detect_stars_opencv
from stellix.evaluation.metrics import DEFAULT_TOLERANCE, EvaluationResult, evaluate_detection
from stellix.photometry import aperture_photometry
from stellix.preprocessing import preprocess_for_detection
from stellix.synthetic import (
    NOISE_LEVELS,
    SyntheticConfig,
    SyntheticImage,
    generate_synthetic_image,
)

METHODS = ("opencv", "dao")
APERTURE_RADIUS = 6.0
ANNULUS_RADII = (9.0, 14.0)
IDENTITY_COLUMNS = ("level", "noise_sigma", "seed", "method")


@dataclass(frozen=True)
class SingleRun:
    """Everything produced by one image: data, detections with photometry, evaluations."""

    synthetic: SyntheticImage
    tables: dict[str, pd.DataFrame]
    evaluations: dict[str, EvaluationResult]
    timings: dict[str, float]


def run_single(
    level: str,
    seed: int,
    base: SyntheticConfig | None = None,
    tolerance: float = DEFAULT_TOLERANCE,
    n_timing_repeats: int = 3,
) -> SingleRun:
    """Generate one image, run both detectors (timed ``n_timing_repeats`` times) and evaluate.

    Timings are medians over the repeats: ``preprocess``, ``opencv`` and ``dao``
    (detector only). Photometry is not part of the timings.
    """
    cfg = replace(base or SyntheticConfig(), gaussian_sigma=NOISE_LEVELS[level], seed=seed)
    synthetic = generate_synthetic_image(cfg)
    image = synthetic.image
    samples: dict[str, list[float]] = {"preprocess": [], "opencv": [], "dao": []}
    first = None
    for _ in range(max(n_timing_repeats, 1)):
        t0 = time.perf_counter()
        pre = preprocess_for_detection(image, gaussian_sigma=cfg.fwhm / 2.0, box_size=64)
        samples["preprocess"].append(time.perf_counter() - t0)
        results = {
            "opencv": detect_stars_opencv(pre),
            "dao": detect_stars_dao(pre, fwhm=cfg.fwhm),
        }
        for method, res in results.items():
            samples[method].append(res.seconds)
        first = first or (pre, results)
    pre, results = first
    tables, evaluations = {}, {}
    for method, res in results.items():
        tab = res.table
        phot = aperture_photometry(
            image, tab.x_local, tab.y_local, pre.valid, APERTURE_RADIUS, ANNULUS_RADII
        )
        tables[method] = pd.concat([tab, phot], axis=1)
        evaluations[method] = evaluate_detection(synthetic.truth, tables[method], tolerance)
    return SingleRun(
        synthetic, tables, evaluations, {k: float(np.median(v)) for k, v in samples.items()}
    )


def run_synthetic_experiments(
    levels: tuple[str, ...] = tuple(NOISE_LEVELS),
    seeds: tuple[int, ...] = tuple(range(100, 110)),
    base: SyntheticConfig | None = None,
    tolerance: float = DEFAULT_TOLERANCE,
    n_timing_repeats: int = 3,
) -> pd.DataFrame:
    """Run every (noise level, seed) combination and return one row per run and method."""
    rows = []
    for level in levels:
        for seed in seeds:
            run = run_single(level, seed, base, tolerance, n_timing_repeats)
            for method in METHODS:
                detect = run.timings[method]
                rows.append(
                    {
                        "level": level,
                        "noise_sigma": NOISE_LEVELS[level],
                        "seed": seed,
                        "method": method,
                        **run.evaluations[method].metrics,
                        "preprocess_seconds": run.timings["preprocess"],
                        "detect_seconds": detect,
                        "total_seconds": run.timings["preprocess"] + detect,
                    }
                )
    return pd.DataFrame(rows)


def summarize_runs(runs: pd.DataFrame) -> pd.DataFrame:
    """Return mean and standard deviation (ddof=1) of every metric per level and method."""
    metrics = [c for c in runs.columns if c not in (*IDENTITY_COLUMNS, "level")]
    grouped = runs.groupby(["level", "method"], sort=False)[metrics]
    summary = grouped.mean().add_suffix("_mean").join(grouped.std().add_suffix("_std"))
    summary["n_runs"] = grouped.size()
    summary = summary.reset_index()
    summary["noise_sigma"] = summary["level"].map(NOISE_LEVELS)
    return summary
