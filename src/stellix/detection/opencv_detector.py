"""OpenCV-based star detector: sigma threshold, connected components, local maxima."""

import math
import time
from dataclasses import asdict, dataclass

import cv2
import numpy as np

from stellix.detection.common import DetectionResult, make_table
from stellix.preprocessing import PreprocessResult


@dataclass(frozen=True)
class OpenCVParams:
    """Tunable parameters of :func:`detect_stars_opencv`."""

    min_area: int = 5
    max_area: int | None = None
    min_circularity: float = 0.2
    min_separation: int = 3
    min_peak_sigma: float | None = None
    centroid_halfwidth: int = 2


def detect_stars_opencv(
    pre: PreprocessResult,
    params: OpenCVParams | None = None,
    n_sigma: float = 5.0,
    origin: tuple[int, int] = (0, 0),
) -> DetectionResult:
    """Detect star candidates in a preprocessed image.

    The sigma threshold mask of ``pre`` is split into connected components
    (8-connectivity). Each component is cut into one candidate per local
    maximum of the smoothed, background-subtracted image (``min_separation``
    pixels apart), which separates close pairs. Candidates are centred with an
    intensity-weighted centroid around their peak.

    Noise filters: components smaller than ``min_area`` (or larger than
    ``max_area``), peaks below ``min_peak_sigma`` (default ``n_sigma``) times
    the noise, and single-peak components with circularity (``4*pi*A/P**2``)
    below ``min_circularity`` (diffraction spikes, cosmic-ray streaks). Blended
    components are exempt from the circularity cut. Invalid / uncovered pixels
    are excluded because ``pre.threshold_mask`` never contains them.
    """
    params = params or OpenCVParams()
    t0 = time.perf_counter()
    sm = pre.smoothed_subtracted
    mask = pre.threshold_mask.astype(np.uint8)
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    area = stats[:, cv2.CC_STAT_AREA]

    # Perimeter -> circularity per component (outer contours only).
    circularity = np.full(n_labels, np.nan)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    for contour in contours:
        px, py = contour[0, 0]
        label = labels[py, px]
        perimeter = cv2.arcLength(contour, True)
        if label > 0 and perimeter > 0:
            circularity[label] = min(4.0 * math.pi * area[label] / perimeter**2, 1.0)

    # Local maxima inside the mask.
    size = 2 * params.min_separation + 1
    work = np.where(pre.threshold_mask, sm, -np.inf).astype(np.float32)
    dilated = cv2.dilate(work, np.ones((size, size), np.uint8))
    peaks_y, peaks_x = np.nonzero((work == dilated) & pre.threshold_mask)

    peak_vals = sm[peaks_y, peaks_x]
    labels_at_peak = labels[peaks_y, peaks_x]
    peaks_per_label = np.bincount(labels_at_peak, minlength=n_labels)
    min_peak = (params.min_peak_sigma if params.min_peak_sigma is not None else n_sigma) * pre.noise

    keep = (area[labels_at_peak] >= params.min_area) & (peak_vals >= min_peak)
    if params.max_area is not None:
        keep &= area[labels_at_peak] <= params.max_area
    single = peaks_per_label[labels_at_peak] == 1
    keep &= ~(single & (circularity[labels_at_peak] < params.min_circularity))
    peaks_y, peaks_x, peak_vals = peaks_y[keep], peaks_x[keep], peak_vals[keep]
    labels_at_peak = labels_at_peak[keep]

    # Intensity-weighted centroids in a small window around each peak.
    hw = params.centroid_halfwidth
    padded = np.pad(np.nan_to_num(np.clip(sm, 0, None)), hw)
    offsets = np.arange(-hw, hw + 1)
    xs = peaks_x[:, None, None] + offsets[None, None, :] + hw
    ys = peaks_y[:, None, None] + offsets[None, :, None] + hw
    windows = padded[ys, xs]
    total = windows.sum(axis=(1, 2))
    total[total == 0] = 1.0
    cx = peaks_x + (windows * offsets[None, None, :]).sum(axis=(1, 2)) / total
    cy = peaks_y + (windows * offsets[None, :, None]).sum(axis=(1, 2)) / total

    table = make_table(
        "opencv",
        cx,
        cy,
        peak_vals,
        origin,
        area=area[labels_at_peak],
        circularity=circularity[labels_at_peak],
    )
    return DetectionResult(
        table, "opencv", time.perf_counter() - t0, {**asdict(params), "n_sigma": n_sigma}
    )
