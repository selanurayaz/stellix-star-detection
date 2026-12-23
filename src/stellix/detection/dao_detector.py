"""Photutils DAOStarFinder-based detector."""

import time
import warnings

import numpy as np
from photutils.detection import DAOStarFinder
from photutils.utils.exceptions import NoDetectionsWarning

from stellix.detection.common import DetectionResult, make_table
from stellix.preprocessing import PreprocessResult, estimate_noise


def detect_stars_dao(
    pre: PreprocessResult,
    fwhm: float = 3.0,
    n_sigma: float = 5.0,
    origin: tuple[int, int] = (0, 0),
) -> DetectionResult:
    """Detect star candidates with DAOStarFinder on the background-subtracted image.

    The threshold is ``n_sigma`` times the sigma-clipped per-pixel noise of the
    (unsmoothed) background-subtracted image. Invalid / uncovered pixels are
    masked and detections whose position falls on one are discarded.
    """
    t0 = time.perf_counter()
    valid = pre.valid
    data = np.where(valid, pre.subtracted, 0.0).astype(np.float32)
    noise = estimate_noise(data, valid)
    finder = DAOStarFinder(threshold=n_sigma * noise, fwhm=fwhm)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NoDetectionsWarning)  # an empty result is valid
        found = finder(data, mask=~valid)
    params = {"fwhm": fwhm, "n_sigma": n_sigma, "noise": noise}
    if found is None or len(found) == 0:
        table = make_table("dao", np.empty(0), np.empty(0), np.empty(0), origin)
        return DetectionResult(table, "dao", time.perf_counter() - t0, params)
    x = np.asarray(found["x_centroid"], dtype=float)
    y = np.asarray(found["y_centroid"], dtype=float)
    on_valid = valid[
        np.clip(np.rint(y).astype(int), 0, valid.shape[0] - 1),
        np.clip(np.rint(x).astype(int), 0, valid.shape[1] - 1),
    ]
    table = make_table(
        "dao",
        x[on_valid],
        y[on_valid],
        np.asarray(found["peak"], dtype=float)[on_valid],
        origin,
        sharpness=np.asarray(found["sharpness"], dtype=float)[on_valid],
        roundness=np.asarray(found["roundness1"], dtype=float)[on_valid],
    )
    return DetectionResult(table, "dao", time.perf_counter() - t0, params)
