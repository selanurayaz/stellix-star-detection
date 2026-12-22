"""Basic statistics of a science image.

All values are computed on the valid pixels only: finite values that lie
inside the coverage area (when a coverage mask is given).
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

DEFAULT_PERCENTILES: tuple[float, ...] = (0.1, 1.0, 5.0, 25.0, 50.0, 75.0, 95.0, 99.0, 99.9)


@dataclass(frozen=True)
class ImageStatistics:
    """Statistics of one image (std uses ``ddof=0``)."""

    width: int
    height: int
    n_pixels: int
    dtype: str
    n_valid: int
    n_nonfinite: int
    n_nan: int
    n_inf: int
    n_outside_coverage: int
    min: float
    max: float
    mean: float
    median: float
    std: float
    percentiles: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return asdict(self)


def valid_pixel_mask(image: np.ndarray, coverage_mask: np.ndarray | None = None) -> np.ndarray:
    """Return a boolean mask of finite pixels inside the coverage area.

    Args:
        image: 2-D image.
        coverage_mask: Optional boolean array of the same shape; ``True`` marks
            pixels that were actually observed (e.g. ``weight > 0``).

    """
    valid = np.isfinite(image)
    if coverage_mask is not None:
        if coverage_mask.shape != image.shape:
            raise ValueError("coverage_mask must have the same shape as the image")
        valid &= coverage_mask.astype(bool)
    return valid


def compute_image_statistics(
    image: np.ndarray,
    coverage_mask: np.ndarray | None = None,
    percentiles: tuple[float, ...] = DEFAULT_PERCENTILES,
) -> ImageStatistics:
    """Compute size, validity counts and intensity statistics of an image.

    Raises:
        ValueError: The image is not 2-D, or it has no valid pixel.

    """
    if image.ndim != 2:
        raise ValueError(f"Expected a 2-D image, got {image.ndim}-D")
    valid = valid_pixel_mask(image, coverage_mask)
    values = image[valid]
    if values.size == 0:
        raise ValueError("Image has no valid pixels")

    height, width = image.shape
    n_nan = int(np.isnan(image).sum()) if image.dtype.kind == "f" else 0
    n_nonfinite = int(image.size - np.isfinite(image).sum())
    pct_values = np.percentile(values, percentiles)
    return ImageStatistics(
        width=int(width),
        height=int(height),
        n_pixels=int(image.size),
        dtype=str(image.dtype),
        n_valid=int(values.size),
        n_nonfinite=n_nonfinite,
        n_nan=n_nan,
        n_inf=n_nonfinite - n_nan,
        n_outside_coverage=0 if coverage_mask is None else int((~coverage_mask.astype(bool)).sum()),
        min=float(values.min()),
        max=float(values.max()),
        mean=float(np.mean(values, dtype=np.float64)),
        median=float(np.median(values)),
        std=float(np.std(values, dtype=np.float64)),
        percentiles={f"{p:g}": float(v) for p, v in zip(percentiles, pct_values, strict=True)},
    )


def compute_histogram(
    image: np.ndarray,
    bins: int = 256,
    value_range: tuple[float, float] | None = None,
    coverage_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(counts, bin_edges)`` of the valid pixel values.

    Without ``value_range`` the 0.1-99.9 percentile range is used, so that a
    few extreme pixels do not squash the distribution into one bin.
    """
    values = image[valid_pixel_mask(image, coverage_mask)]
    if values.size == 0:
        raise ValueError("Image has no valid pixels")
    if value_range is None:
        low, high = np.percentile(values, [0.1, 99.9])
        value_range = (float(low), float(high))
    return np.histogram(values, bins=bins, range=value_range)
