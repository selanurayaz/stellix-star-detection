"""Display-only helpers: preview images and histograms.

Everything here produces *new* arrays for viewing. The science array passed in
is never modified; photometry must keep using the original data.
"""

from pathlib import Path

import numpy as np
from astropy.visualization import AsinhStretch, LinearStretch, PercentileInterval, ZScaleInterval
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from stellix.image_io.statistics import valid_pixel_mask


def compute_display_limits(
    image: np.ndarray,
    method: str = "zscale",
    percentile: float = 99.5,
    coverage_mask: np.ndarray | None = None,
) -> tuple[float, float]:
    """Return ``(vmin, vmax)`` for viewing, from valid pixels only.

    Args:
        image: 2-D science image.
        method: ``"zscale"`` or ``"percentile"``.
        percentile: Central percentage kept by the percentile method.
        coverage_mask: Optional ``True`` = observed pixel mask.

    """
    values = image[valid_pixel_mask(image, coverage_mask)]
    if values.size == 0:
        raise ValueError("Image has no valid pixels")
    if method == "zscale":
        interval = ZScaleInterval()
    elif method == "percentile":
        interval = PercentileInterval(percentile)
    else:
        raise ValueError(f"Unknown method {method!r}; use 'zscale' or 'percentile'")
    vmin, vmax = interval.get_limits(values)
    return float(vmin), float(vmax)


def normalize_for_display(
    image: np.ndarray,
    limits: tuple[float, float] | None = None,
    stretch: str = "linear",
    coverage_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Return a new ``float32`` array in ``[0, 1]`` for display purposes only.

    Pixels that are invalid or outside the coverage area become 0. The input
    array is left untouched, so this result must never be used for photometry.

    Args:
        image: 2-D science image.
        limits: ``(vmin, vmax)``; computed with ZScale when omitted.
        stretch: ``"linear"`` or ``"asinh"``.
        coverage_mask: Optional ``True`` = observed pixel mask.

    """
    if limits is None:
        limits = compute_display_limits(image, coverage_mask=coverage_mask)
    vmin, vmax = limits
    if not vmax > vmin:
        raise ValueError("Display limits must satisfy vmax > vmin")
    if stretch == "linear":
        stretcher = LinearStretch()
    elif stretch == "asinh":
        stretcher = AsinhStretch(a=0.1)
    else:
        raise ValueError(f"Unknown stretch {stretch!r}; use 'linear' or 'asinh'")

    valid = valid_pixel_mask(image, coverage_mask)
    display = np.zeros(image.shape, dtype=np.float32)
    scaled = (image[valid].astype(np.float64) - vmin) / (vmax - vmin)
    display[valid] = stretcher(np.clip(scaled, 0.0, 1.0)).astype(np.float32)
    return display


def save_preview(display: np.ndarray, path: str | Path, title: str = "", dpi: int = 150) -> Path:
    """Save a grayscale preview of a normalised display image (FITS origin: bottom-left)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig = Figure(figsize=(8, 8), dpi=dpi)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    ax.imshow(display, cmap="gray", origin="lower", vmin=0.0, vmax=1.0, interpolation="nearest")
    ax.set_title(title)
    ax.set_xlabel("x [pixel]")
    ax.set_ylabel("y [pixel]")
    fig.tight_layout()
    fig.savefig(out)
    return out


def save_histogram(
    counts: np.ndarray,
    edges: np.ndarray,
    path: str | Path,
    title: str = "",
    xlabel: str = "Pixel value",
    dpi: int = 150,
) -> Path:
    """Save a pixel intensity histogram (log-scaled counts)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig = Figure(figsize=(8, 5), dpi=dpi)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    ax.stairs(counts, edges, fill=True, color="0.3")
    ax.set_yscale("log")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Number of pixels")
    fig.tight_layout()
    fig.savefig(out)
    return out
