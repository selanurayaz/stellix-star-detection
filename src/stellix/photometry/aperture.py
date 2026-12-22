"""Relative aperture photometry on the original (unfiltered) science image.

Fluxes are in the image's own units (e.g. electrons/s) summed over the
aperture after subtracting the local annulus background. Without a
calibrated zero point only *relative* quantities are given (``rel_flux``,
``rel_mag``); no absolute magnitude or luminosity is claimed.
"""

import math

import numpy as np
import pandas as pd
from astropy.stats import sigma_clipped_stats
from photutils.aperture import CircularAnnulus, CircularAperture

FLAG_COLUMNS: tuple[str, ...] = (
    "flag_edge",
    "flag_invalid",
    "flag_saturated",
    "flag_bad_background",
    "flag_nonpositive_flux",
)


def aperture_photometry(
    image: np.ndarray,
    x: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    aperture_radius: float = 4.0,
    annulus_radii: tuple[float, float] = (6.0, 10.0),
    saturation_level: float | None = None,
    min_valid_fraction: float = 0.9,
    min_annulus_pixels: int = 20,
) -> pd.DataFrame:
    """Measure circular-aperture photometry at ``(x, y)`` (local, 0-based pixel coordinates).

    Args:
        image: ORIGINAL science image (never a filtered or normalised one).
        x: Column coordinates of the sources in ``image``.
        y: Row coordinates of the sources in ``image``.
        valid: ``True`` where pixels are finite and covered.
        aperture_radius: Aperture radius in pixels (fractional pixel overlap is exact).
        annulus_radii: Inner and outer radii of the background annulus.
        saturation_level: Pixel value regarded as saturated; ``None`` disables the check.
        min_valid_fraction: Minimum valid fraction of the aperture area.
        min_annulus_pixels: Minimum number of valid annulus pixels for a background estimate.

    Returns:
        One row per source with ``flux`` (background-subtracted), ``background``
        (per pixel), ``peak_pixel``, ``peak_above_bkg``, ``rel_flux``, ``rel_mag``
        and boolean ``flag_*`` columns plus ``reliable`` (no flag set). The
        relative magnitudes use the brightest reliable source as reference
        (0 mag) and are NaN for non-positive flux.

    """
    if annulus_radii[0] <= aperture_radius or annulus_radii[1] <= annulus_radii[0]:
        raise ValueError("annulus must lie outside the aperture: r_in > r_ap and r_out > r_in")
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    ones = np.ones(image.shape)
    data = np.where(valid, image, 0.0)
    rows = []
    for xi, yi in zip(x, y, strict=True):
        ap_mask = CircularAperture((xi, yi), aperture_radius).to_mask(method="exact")
        an_mask = CircularAnnulus((xi, yi), *annulus_radii).to_mask(method="center")
        w_ap = ap_mask.data
        ap_data = ap_mask.cutout(data, fill_value=0.0)
        ap_valid = ap_mask.cutout(valid.astype(float), fill_value=0.0)
        ap_inside = ap_mask.cutout(ones, fill_value=0.0)
        an_w = an_mask.data
        an_data = an_mask.cutout(data, fill_value=0.0)
        an_valid = an_mask.cutout(valid.astype(float), fill_value=0.0) > 0
        an_inside = an_mask.cutout(ones, fill_value=0.0)
        if ap_data is None or an_data is None:
            rows.append(
                dict.fromkeys(("flux", "background", "peak_pixel", "peak_above_bkg"), np.nan)
                | {
                    "flag_edge": True,
                    "flag_invalid": True,
                    "flag_saturated": False,
                    "flag_bad_background": True,
                    "flag_nonpositive_flux": True,
                }
            )
            continue

        ap_area = float((w_ap * ap_inside).sum())
        ap_valid_area = float((w_ap * ap_valid).sum())
        annulus_pixels = an_data[(an_w > 0) & an_valid]
        flag_edge = bool(ap_area < w_ap.sum() - 1e-9 or (an_w * (1 - an_inside)).sum() > 0)
        flag_invalid = bool(ap_valid_area < min_valid_fraction * w_ap.sum())
        flag_bad_bkg = annulus_pixels.size < min_annulus_pixels
        if flag_bad_bkg:
            background = np.nan
        else:
            _, background, _ = sigma_clipped_stats(annulus_pixels, sigma=3.0)
        flux = float((w_ap * ap_valid * ap_data).sum() - background * ap_valid_area)
        ap_pixels = ap_data[(w_ap > 0) & (ap_valid > 0)]
        peak_pixel = float(ap_pixels.max()) if ap_pixels.size else np.nan
        flag_sat = bool(saturation_level is not None and peak_pixel >= saturation_level)
        rows.append(
            {
                "flux": flux,
                "background": float(background),
                "peak_pixel": peak_pixel,
                "peak_above_bkg": peak_pixel - float(background),
                "flag_edge": flag_edge,
                "flag_invalid": flag_invalid,
                "flag_saturated": flag_sat,
                "flag_bad_background": bool(flag_bad_bkg),
                "flag_nonpositive_flux": not (np.isfinite(flux) and flux > 0),
            }
        )
    table = pd.DataFrame(
        rows, columns=["flux", "background", "peak_pixel", "peak_above_bkg", *FLAG_COLUMNS]
    )
    table["reliable"] = ~table[list(FLAG_COLUMNS)].any(axis=1)
    return add_relative_brightness(table)


def add_relative_brightness(table: pd.DataFrame) -> pd.DataFrame:
    """Add ``rel_flux`` and ``rel_mag`` relative to the brightest reliable source.

    ``rel_mag = -2.5*log10(rel_flux)`` is only computed for positive flux; it
    is an instrumental relative magnitude with an arbitrary zero point.
    """
    out = table.copy()
    out["rel_flux"] = np.nan
    out["rel_mag"] = np.nan
    good = out["reliable"] & (out["flux"] > 0)
    if good.any():
        reference = out.loc[good, "flux"].max()
        positive = out["flux"] > 0
        out.loc[positive, "rel_flux"] = out.loc[positive, "flux"] / reference
        out.loc[positive, "rel_mag"] = -2.5 * np.log10(out.loc[positive, "rel_flux"])
    return out


def expected_gaussian_fraction(aperture_radius: float, fwhm: float) -> float:
    """Return the flux fraction of a circular Gaussian PSF inside a circular aperture."""
    sigma = fwhm / (2.0 * math.sqrt(2.0 * math.log(2.0)))
    return 1.0 - math.exp(-(aperture_radius**2) / (2.0 * sigma**2))
