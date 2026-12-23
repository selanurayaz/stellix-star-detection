"""Display-only image encoding helpers (scientific pixel values are never modified)."""

import io

import numpy as np
from PIL import Image

from stellix.image_io import compute_display_limits, normalize_for_display


def encode_png(gray: np.ndarray) -> bytes:
    """Encode a uint8 array as a PNG, flipping rows so the FITS origin is bottom-left."""
    buffer = io.BytesIO()
    Image.fromarray(np.flipud(gray), "L").save(buffer, "PNG", compress_level=3)
    return buffer.getvalue()


def to_png(image: np.ndarray) -> bytes:
    """Encode a display-only image (black background, white stars) as PNG.

    The array is a *copy* normalised for viewing (limits from the median + 1.5 robust sigma
    to the 99.5th percentile and an asinh stretch); scientific pixel values are never
    modified. Rows are flipped so that the FITS origin (bottom-left) is shown correctly.
    """
    valid = np.isfinite(image)
    values = image[valid]
    median = float(np.median(values))
    sigma = 1.4826 * float(np.median(np.abs(values - median)))  # robust noise estimate
    low, high = median + 1.5 * sigma, float(np.percentile(values, 99.5))
    display = normalize_for_display(image, (float(low), float(high)), stretch="asinh")
    return encode_png(np.rint(255 * display).astype(np.uint8))


def cutout_png(image: np.ndarray, x: float, y: float, half: int) -> bytes:
    """Return a ``(2*half+1)`` square display cut-out centred on pixel ``(round(x), round(y))``.

    Pixels outside the image are padded with NaN (drawn black). ``image`` is not modified.
    """
    size = 2 * half + 1
    ix, iy = int(round(x)), int(round(y))
    out = np.full((size, size), np.nan, dtype=np.float32)
    y0, x0 = iy - half, ix - half
    ys, xs = max(y0, 0), max(x0, 0)
    ye, xe = min(y0 + size, image.shape[0]), min(x0 + size, image.shape[1])
    if ye > ys and xe > xs:
        out[ys - y0 : ye - y0, xs - x0 : xe - x0] = image[ys:ye, xs:xe]
    valid = np.isfinite(out)
    if not valid.any():
        return encode_png(np.zeros((size, size), np.uint8))
    limits = compute_display_limits(out, "zscale", coverage_mask=valid)
    display = normalize_for_display(out, limits, "asinh", valid)
    return encode_png(np.rint(255 * display).astype(np.uint8))


def black_point(gray: np.ndarray, k: float = 1.0) -> np.ndarray:
    """Return a display copy of an 8-bit preview with the sky background pushed to black.

    The black point is the preview's median plus ``k`` robust sigmas (zero pixels, i.e. missing
    coverage, are ignored). Only the display copy changes; no scientific value is touched.
    """
    valid = gray > 0
    if not valid.any():
        return gray
    values = gray[valid].astype(np.float32)
    median = float(np.median(values))
    sigma = 1.4826 * float(np.median(np.abs(values - median)))
    low = min(median + k * max(sigma, 1.0), 250.0)
    scaled = np.clip((gray.astype(np.float32) - low) / (255.0 - low), 0.0, 1.0) ** 0.7
    return np.rint(255 * scaled).astype(np.uint8)
