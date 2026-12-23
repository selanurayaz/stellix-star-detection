"""Analysis workflow used by the UI; it only calls the existing STELLIX engine."""

import math
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from stellix.detection import detect_stars_dao, detect_stars_opencv, flag_artifact_candidates
from stellix.image_io import compute_display_limits, normalize_for_display
from stellix.photometry import aperture_photometry
from stellix.preprocessing import median_filter_masked, preprocess_for_detection

BRIGHT_SIGMA = 2000.0  # artefact sources: peak >= 2000 x noise (same a-priori value as the scripts)
MEDIAN_MAX_PIXELS = 2_500_000  # median filter needs several image copies; skip above this size


@dataclass
class AnalysisParams:
    """User-selectable analysis parameters."""

    methods: tuple[str, ...] = ("opencv", "dao")
    n_sigma: float = 5.0
    fwhm: float = 2.5
    gaussian_sigma: float = 1.25
    box_size: int = 64
    aperture_radius: float = 3.75
    annulus: tuple[float, float] = (6.25, 10.0)


@dataclass
class AnalysisResult:
    """Detections, photometry and down-sampled preview stages of one analysis."""

    label: str
    kind: str
    origin: tuple[int, int]
    shape: tuple[int, int]
    stride: int
    params: AnalysisParams
    timings: dict[str, float]
    noise: float
    n_valid: int
    tables: dict[str, pd.DataFrame]
    stages: dict[str, np.ndarray] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def default_apertures(fwhm: float) -> tuple[float, tuple[float, float]]:
    """Return default aperture radius and annulus radii for a given FWHM."""
    return round(1.5 * fwhm, 2), (round(2.5 * fwhm, 2), round(4.0 * fwhm, 2))


def _preview(display: np.ndarray, stride: int) -> np.ndarray:
    return np.rint(255 * display[::stride, ::stride]).astype(np.uint8)


def analyze(
    image: np.ndarray,
    weight: np.ndarray | None,
    origin: tuple[int, int],
    params: AnalysisParams,
    label: str,
    kind: str,
    preview_max: int = 900,
) -> AnalysisResult:
    """Preprocess, detect, measure photometry and build preview stages.

    ``image`` is the (cut-out of the) original science image; it is never
    modified. Photometry uses its original pixels, previews use separate
    normalised copies. Coordinates in the tables are full-frame (``origin``).
    """
    timings: dict[str, float] = {}
    t0 = time.perf_counter()
    pre = preprocess_for_detection(
        image, weight, params.gaussian_sigma, params.box_size, params.n_sigma
    )
    timings["preprocess"] = time.perf_counter() - t0

    detectors = {
        "opencv": lambda: detect_stars_opencv(pre, n_sigma=params.n_sigma, origin=origin),
        "dao": lambda: detect_stars_dao(pre, params.fwhm, params.n_sigma, origin),
    }
    tables: dict[str, pd.DataFrame] = {}
    for method in params.methods:
        res = detectors[method]()
        timings[method] = res.seconds
        phot = aperture_photometry(
            image,
            res.table.x_local,
            res.table.y_local,
            pre.valid,
            params.aperture_radius,
            params.annulus,
        )
        tables[method] = flag_artifact_candidates(
            pd.concat([res.table, phot], axis=1), BRIGHT_SIGMA * pre.noise
        )

    stride = max(1, math.ceil(max(image.shape) / preview_max))
    limits = compute_display_limits(image, "zscale", coverage_mask=pre.valid)
    sub_limits = compute_display_limits(pre.subtracted, "zscale", coverage_mask=pre.valid)
    stages = {
        "Orijinal": _preview(normalize_for_display(image, limits, "asinh", pre.valid), stride),
        "Gaussian": _preview(
            normalize_for_display(pre.smoothed, limits, "asinh", pre.valid), stride
        ),
        "Arka plan modeli": _preview(
            normalize_for_display(pre.background, limits, "asinh", pre.valid), stride
        ),
        "Arka planı çıkarılmış": _preview(
            normalize_for_display(pre.subtracted, sub_limits, "linear", pre.valid), stride
        ),
        "Eşiklenmiş": _preview(pre.threshold_mask.astype(np.float32), stride),
    }
    notes = []
    if image.size <= MEDIAN_MAX_PIXELS:
        median = median_filter_masked(image, 3, pre.valid)
        stages["Median"] = _preview(
            normalize_for_display(median, limits, "asinh", pre.valid), stride
        )
    else:
        notes.append("Median filtresi bellek nedeniyle büyük görüntüde atlandı (kesit seçin).")
    return AnalysisResult(
        label,
        kind,
        origin,
        image.shape,
        stride,
        params,
        timings,
        float(pre.noise),
        int(pre.valid.sum()),
        tables,
        stages,
        notes,
    )
