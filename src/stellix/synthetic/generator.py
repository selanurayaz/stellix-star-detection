"""Parametric synthetic star field generator.

Images are SYNTHETIC test data for controlled algorithm evaluation; they must
never be presented as real telescope data. Pixel coordinates are 0-based and
refer to pixel centres in NumPy order (``image[y, x]``). Pixel values are in
electrons. Each star is a circular 2-D Gaussian sampled at pixel centres and
normalised so that its integrated flux equals the ground-truth ``flux``.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.io import fits

from stellix.image_io.visualization import normalize_for_display, save_preview

FWHM_TO_SIGMA = 1.0 / (2.0 * math.sqrt(2.0 * math.log(2.0)))

#: Gaussian (read) noise in electrons for the example noise levels; Poisson noise is also on.
NOISE_LEVELS: dict[str, float] = {"low": 2.0, "medium": 8.0, "high": 25.0}


@dataclass(frozen=True)
class SyntheticConfig:
    """Parameters of a synthetic image (``shape`` is ``(height, width)``)."""

    shape: tuple[int, int] = (512, 512)
    n_stars: int = 100
    fwhm: float = 3.0
    background: float = 100.0
    flux_range: tuple[float, float] = (500.0, 50000.0)
    gaussian_sigma: float = 0.0
    poisson: bool = True
    edge_margin: float = 10.0
    seed: int | None = 0

    @property
    def sigma_psf(self) -> float:
        """Gaussian PSF standard deviation in pixels."""
        return self.fwhm * FWHM_TO_SIGMA

    @property
    def background_noise(self) -> float:
        """Expected per-pixel noise standard deviation in a star-free region."""
        variance = self.gaussian_sigma**2 + (self.background if self.poisson else 0.0)
        return math.sqrt(variance)


@dataclass(frozen=True)
class SyntheticImage:
    """A synthetic image, its noise-free version and the ground truth table."""

    image: np.ndarray
    clean: np.ndarray
    truth: pd.DataFrame
    config: SyntheticConfig


def render_stars(
    shape: tuple[int, int],
    x: np.ndarray,
    y: np.ndarray,
    flux: np.ndarray,
    fwhm: float,
) -> np.ndarray:
    """Render Gaussian stars (integrated flux ``flux``) into a zero background image."""
    height, width = shape
    sigma = fwhm * FWHM_TO_SIGMA
    radius = math.ceil(5.0 * sigma)
    image = np.zeros(shape, dtype=np.float64)
    for xi, yi, fi in zip(x, y, flux, strict=True):
        x0, y0 = round(float(xi)), round(float(yi))
        xs = np.arange(max(x0 - radius, 0), min(x0 + radius + 1, width))
        ys = np.arange(max(y0 - radius, 0), min(y0 + radius + 1, height))
        if xs.size == 0 or ys.size == 0:
            continue
        gx = np.exp(-((xs - xi) ** 2) / (2.0 * sigma**2))
        gy = np.exp(-((ys - yi) ** 2) / (2.0 * sigma**2))
        image[ys[:, None], xs[None, :]] += fi / (2.0 * math.pi * sigma**2) * gy[:, None] * gx
    return image


def generate_synthetic_image(
    config: SyntheticConfig | None = None,
    x: np.ndarray | None = None,
    y: np.ndarray | None = None,
    flux: np.ndarray | None = None,
) -> SyntheticImage:
    """Generate a synthetic star field.

    Star positions/fluxes are drawn at random (uniform positions inside the
    edge margin, log-uniform fluxes) unless ``x``, ``y`` and ``flux`` are all
    given. The same ``config.seed`` always gives the same image.
    """
    config = config or SyntheticConfig()
    rng = np.random.default_rng(config.seed)
    height, width = config.shape
    if x is None and y is None and flux is None:
        m = config.edge_margin
        x = rng.uniform(m, width - 1 - m, config.n_stars)
        y = rng.uniform(m, height - 1 - m, config.n_stars)
        low, high = config.flux_range
        flux = np.exp(rng.uniform(math.log(low), math.log(high), config.n_stars))
    elif x is None or y is None or flux is None:
        raise ValueError("x, y and flux must be given together")
    x, y, flux = (np.asarray(a, dtype=np.float64) for a in (x, y, flux))
    if not (x.shape == y.shape == flux.shape and x.ndim == 1):
        raise ValueError("x, y and flux must be 1-D arrays of equal length")
    if config.fwhm <= 0 or config.background < 0 or config.gaussian_sigma < 0:
        raise ValueError("fwhm must be > 0; background and gaussian_sigma must be >= 0")

    clean = config.background + render_stars(config.shape, x, y, flux, config.fwhm)
    noisy = rng.poisson(clean).astype(np.float64) if config.poisson else clean.copy()
    if config.gaussian_sigma > 0:
        noisy += rng.normal(0.0, config.gaussian_sigma, config.shape)

    truth = pd.DataFrame(
        {
            "id": np.arange(x.size),
            "x": x,
            "y": y,
            "flux": flux,
            "peak_amplitude": flux / (2.0 * math.pi * config.sigma_psf**2),
            "fwhm": config.fwhm,
        }
    )
    return SyntheticImage(noisy.astype(np.float32), clean.astype(np.float32), truth, config)


def save_synthetic(result: SyntheticImage, out_dir: str | Path, name: str) -> dict[str, Path]:
    """Save ``<name>.fits``, ``<name>.png`` and ``<name>_truth.csv`` in ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = result.config
    hdu = fits.PrimaryHDU(result.image)
    hdu.header["SYNTH"] = (True, "SYNTHETIC image - NOT real telescope data")
    hdu.header["BUNIT"] = "ELECTRONS"
    hdu.header["SEED"] = (-1 if cfg.seed is None else cfg.seed, "random seed (-1 = none)")
    hdu.header["NSTARS"] = len(result.truth)
    hdu.header["FWHM"] = (cfg.fwhm, "PSF FWHM [pixel]")
    hdu.header["BACKGRND"] = (cfg.background, "mean background [e-]")
    hdu.header["RDNOISE"] = (cfg.gaussian_sigma, "gaussian noise sigma [e-]")
    hdu.header["POISSON"] = (cfg.poisson, "poisson noise enabled")
    hdu.header["COMMENT"] = "Ground truth: see accompanying *_truth.csv (0-based pixel coords)."
    paths = {
        "fits": out / f"{name}.fits",
        "png": out / f"{name}.png",
        "csv": out / f"{name}_truth.csv",
    }
    hdu.writeto(paths["fits"], overwrite=True)
    save_preview(
        normalize_for_display(result.image, stretch="asinh"),
        paths["png"],
        f"SYNTHETIC: {name} (seed={cfg.seed}, noise sigma~{cfg.background_noise:.1f} e-)",
    )
    result.truth.to_csv(paths["csv"], index=False)
    return paths
