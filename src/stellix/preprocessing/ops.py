"""Detection-oriented preprocessing: masks, filters, background, noise, thresholds.

Every function returns new arrays and never modifies its input. The filtered
or background-subtracted images are for *detection only*; photometry must use
the original, unfiltered science pixels.

Invalid pixels (NaN/inf or zero weight) are never allowed to leak into valid
neighbours: filters use normalised convolution or fill with real neighbouring
values, and invalid pixels are set back to NaN in the output.
"""

from dataclasses import dataclass

import numpy as np
from astropy.stats import sigma_clipped_stats
from scipy import ndimage
from scipy.interpolate import RegularGridInterpolator


def build_valid_mask(image: np.ndarray, weight: np.ndarray | None = None) -> np.ndarray:
    """Return ``True`` for finite pixels that were observed (``weight > 0`` if given)."""
    valid = np.isfinite(image)
    if weight is not None:
        if weight.shape != image.shape:
            raise ValueError("weight must have the same shape as the image")
        valid &= np.isfinite(weight) & (weight > 0)
    return valid


def gaussian_filter_masked(image: np.ndarray, sigma: float, valid: np.ndarray) -> np.ndarray:
    """Gaussian smoothing by normalised convolution; invalid pixels stay NaN."""
    data = np.where(valid, image, 0.0).astype(np.float32)
    norm = ndimage.gaussian_filter(valid.astype(np.float32), sigma, mode="nearest")
    smooth = ndimage.gaussian_filter(data, sigma, mode="nearest")
    out = np.full(image.shape, np.nan, dtype=np.float32)
    ok = valid & (norm > 1e-3)
    out[ok] = smooth[ok] / norm[ok]
    return out


def median_filter_masked(image: np.ndarray, size: int, valid: np.ndarray) -> np.ndarray:
    """Median filter; invalid pixels are first replaced by their nearest valid pixel.

    Memory use is several times the image size, so apply it to cut-outs of very
    large images. Invalid pixels are set back to NaN in the output.
    """
    if not valid.any():
        return np.full(image.shape, np.nan, dtype=np.float32)
    filled = np.asarray(image, dtype=np.float32)
    if not valid.all():
        rows, cols = ndimage.distance_transform_edt(
            ~valid, return_distances=False, return_indices=True
        )
        filled = filled[rows, cols]
    out = ndimage.median_filter(filled, size=size, mode="nearest")
    out[~valid] = np.nan
    return out


@dataclass(frozen=True)
class BackgroundModel:
    """Smooth background and local noise (RMS) maps, defined for every pixel."""

    background: np.ndarray
    rms: np.ndarray


def estimate_background(
    image: np.ndarray,
    valid: np.ndarray,
    box_size: int = 64,
    clip_sigma: float = 3.0,
    min_valid_fraction: float = 0.3,
) -> BackgroundModel:
    """Estimate the background with sigma-clipped medians in boxes, bilinearly interpolated.

    Boxes with too few valid pixels are filled from the nearest good box.
    """
    height, width = image.shape
    ny, nx = -(-height // box_size), -(-width // box_size)
    med = np.full((ny, nx), np.nan)
    std = np.full((ny, nx), np.nan)
    for j in range(ny):
        for i in range(nx):
            ys = slice(j * box_size, min((j + 1) * box_size, height))
            xs = slice(i * box_size, min((i + 1) * box_size, width))
            mask = valid[ys, xs]
            if mask.mean() < min_valid_fraction:
                continue
            _, med[j, i], std[j, i] = sigma_clipped_stats(image[ys, xs][mask], sigma=clip_sigma)
    good = np.isfinite(med)
    if not good.any():
        raise ValueError("Not enough valid pixels to estimate the background")
    if not good.all():
        idx = ndimage.distance_transform_edt(~good, return_distances=False, return_indices=True)
        med, std = med[tuple(idx)], std[tuple(idx)]
    centers_y = np.minimum((np.arange(ny) + 0.5) * box_size, height - 0.5) - 0.5
    centers_x = np.minimum((np.arange(nx) + 0.5) * box_size, width - 0.5) - 0.5
    grid = (np.arange(height), np.arange(width))
    mesh = np.stack(np.meshgrid(*grid, indexing="ij"), axis=-1).reshape(-1, 2)
    maps = []
    for coarse in (med, std):
        if ny > 1 and nx > 1:
            interp = RegularGridInterpolator(
                (centers_y, centers_x), coarse, bounds_error=False, fill_value=None
            )
            maps.append(interp(mesh).reshape(height, width).astype(np.float32))
        else:
            maps.append(np.full((height, width), coarse.mean(), dtype=np.float32))
    return BackgroundModel(background=maps[0], rms=maps[1])


def estimate_background_masked(
    image: np.ndarray,
    valid: np.ndarray,
    box_size: int = 64,
    source_sigma: float = 3.0,
    dilate_iterations: int = 6,
    smooth_sigma: float = 1.5,
) -> BackgroundModel:
    """Estimate the background in two passes, excluding bright sources in the second.

    Pass 1 gives a rough model; pixels above ``source_sigma`` (after smoothing)
    and their dilated surroundings are masked out; pass 2 re-estimates the
    background from the remaining pixels. This avoids over-subtraction (dark
    rings) around bright stars and their extended wings.
    """
    first = estimate_background(image, valid, box_size=box_size)
    sub = np.where(valid, image - first.background, np.nan).astype(np.float32)
    smooth = gaussian_filter_masked(sub, smooth_sigma, valid)
    finite = valid & np.isfinite(smooth)
    noise = estimate_noise(smooth, finite)
    sources = ndimage.binary_dilation(
        threshold_image(smooth, noise, source_sigma, valid), iterations=dilate_iterations
    )
    usable = valid & ~sources
    if usable.sum() < 0.2 * valid.sum():
        usable = valid
    return estimate_background(image, usable, box_size=box_size)


def estimate_noise(
    image: np.ndarray, valid: np.ndarray, sigma: float = 3.0, maxiters: int = 5
) -> float:
    """Sigma-clipped standard deviation of the valid pixels (robust to stars)."""
    if not valid.any():
        raise ValueError("No valid pixels")
    _, _, std = sigma_clipped_stats(image[valid], sigma=sigma, maxiters=maxiters)
    return float(std)


def threshold_image(
    image: np.ndarray,
    noise: float | np.ndarray,
    n_sigma: float = 5.0,
    valid: np.ndarray | None = None,
) -> np.ndarray:
    """Return a boolean mask of pixels above ``n_sigma * noise``.

    ``noise`` may be a scalar (global threshold) or an RMS map (adaptive,
    locally varying threshold). Invalid pixels are never selected.
    """
    with np.errstate(invalid="ignore"):
        mask = image > n_sigma * noise
    if valid is not None:
        mask &= valid
    return mask & np.isfinite(image)


def morphological_open_close(
    mask: np.ndarray, open_iterations: int = 1, close_iterations: int = 0
) -> np.ndarray:
    """Apply optional binary opening then closing (3x3); opening can remove faint small stars."""
    out = mask.astype(bool)
    structure = np.ones((3, 3), dtype=bool)
    if open_iterations > 0:
        out = ndimage.binary_opening(out, structure, iterations=open_iterations)
    if close_iterations > 0:
        out = ndimage.binary_closing(out, structure, iterations=close_iterations)
    return out


@dataclass(frozen=True)
class PreprocessResult:
    """Outputs of :func:`preprocess_for_detection` (all derived from a copy of the input)."""

    valid: np.ndarray
    smoothed: np.ndarray
    background: np.ndarray
    rms: np.ndarray
    subtracted: np.ndarray
    smoothed_subtracted: np.ndarray
    noise: float
    threshold_mask: np.ndarray


def preprocess_for_detection(
    image: np.ndarray,
    weight: np.ndarray | None = None,
    gaussian_sigma: float = 1.5,
    box_size: int = 64,
    n_sigma: float = 5.0,
    mask_sources: bool = True,
) -> PreprocessResult:
    """Run mask -> background -> subtraction -> Gaussian smoothing -> sigma threshold."""
    valid = build_valid_mask(image, weight)
    smoothed = gaussian_filter_masked(image, gaussian_sigma, valid)
    estimator = estimate_background_masked if mask_sources else estimate_background
    model = estimator(image, valid, box_size=box_size)
    subtracted = np.where(valid, image - model.background, np.nan).astype(np.float32)
    smoothed_sub = gaussian_filter_masked(subtracted, gaussian_sigma, valid)
    noise = estimate_noise(smoothed_sub, valid & np.isfinite(smoothed_sub))
    mask = threshold_image(smoothed_sub, noise, n_sigma, valid)
    return PreprocessResult(
        valid, smoothed, model.background, model.rms, subtracted, smoothed_sub, noise, mask
    )
