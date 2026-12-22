"""Tests for star detection and aperture photometry (synthetic data only)."""

import numpy as np
import pytest
from scipy.spatial import cKDTree

from stellix.detection import COLUMNS, detect_stars_dao, detect_stars_opencv
from stellix.photometry import add_relative_brightness, aperture_photometry
from stellix.preprocessing import build_valid_mask, preprocess_for_detection
from stellix.synthetic import SyntheticConfig, generate_synthetic_image

KNOWN_X = np.array([40.3, 90.7, 150.2, 60.5, 120.8])
KNOWN_Y = np.array([50.6, 130.4, 70.9, 180.2, 200.5])
KNOWN_FLUX = np.array([8000.0, 12000.0, 6000.0, 20000.0, 10000.0])


def known_image(sigma: float = 3.0, seed: int = 5):
    cfg = SyntheticConfig(shape=(256, 256), fwhm=3.0, gaussian_sigma=sigma, seed=seed)
    return generate_synthetic_image(cfg, x=KNOWN_X, y=KNOWN_Y, flux=KNOWN_FLUX)


def match(table, x, y, radius=1.0):
    """Return (n_matched, offsets) of truth positions to detections."""
    tree = cKDTree(table[["x", "y"]].to_numpy())
    dist, idx = tree.query(np.column_stack([x, y]))
    ok = dist < radius
    return int(ok.sum()), dist[ok]


@pytest.mark.parametrize("detector", ["opencv", "dao"])
def test_detects_known_stars_with_accurate_coordinates(detector: str) -> None:
    res = known_image()
    pre = preprocess_for_detection(res.image, box_size=32)
    out = detect_stars_opencv(pre) if detector == "opencv" else detect_stars_dao(pre, fwhm=3.0)
    assert list(out.table.columns) == list(COLUMNS)
    n, dist = match(out.table, KNOWN_X, KNOWN_Y)
    assert n == len(KNOWN_X)
    assert dist.max() < 0.35
    assert out.seconds > 0 and out.method == detector


@pytest.mark.parametrize("detector", ["opencv", "dao"])
def test_empty_image_gives_no_detections(detector: str) -> None:
    flat = np.full((128, 128), 100.0, dtype=np.float32)
    flat += np.random.default_rng(0).normal(0, 0.0, flat.shape).astype(np.float32)
    pre = preprocess_for_detection(flat, box_size=32)
    out = detect_stars_opencv(pre) if detector == "opencv" else detect_stars_dao(pre)
    assert len(out) == 0
    assert list(out.table.columns) == list(COLUMNS)


def test_pure_noise_gives_few_false_detections() -> None:
    cfg = SyntheticConfig(shape=(256, 256), n_stars=0, gaussian_sigma=5.0, seed=11)
    pre = preprocess_for_detection(generate_synthetic_image(cfg).image, box_size=32)
    assert len(detect_stars_opencv(pre)) <= 3
    assert len(detect_stars_dao(pre)) <= 3


def test_close_stars_are_separated_by_opencv() -> None:
    cfg = SyntheticConfig(shape=(96, 96), fwhm=3.0, gaussian_sigma=2.0, seed=2)
    x, y = np.array([40.0, 47.0]), np.array([48.0, 48.0])  # 7 px apart, FWHM = 3 px
    res = generate_synthetic_image(cfg, x=x, y=y, flux=np.array([20000.0, 15000.0]))
    pre = preprocess_for_detection(res.image, box_size=32)
    out = detect_stars_opencv(pre).table
    assert len(out) == 2
    n, dist = match(out, x, y)
    assert n == 2 and dist.max() < 0.3


def test_invalid_pixels_and_coverage_are_excluded() -> None:
    res = known_image()
    image = res.image.copy()
    weight = np.ones_like(image)
    weight[:, 100:] = 0.0  # right half not covered (contains stars 2 and 4: x=120.8,150.2)
    image[0:20, 0:20] = np.nan
    pre = preprocess_for_detection(image, weight, box_size=32)
    for out in (detect_stars_opencv(pre), detect_stars_dao(pre)):
        assert (out.table.x_local < 100).all()
        n, _ = match(out.table, KNOWN_X[KNOWN_X < 100], KNOWN_Y[KNOWN_X < 100])
        assert n == (KNOWN_X < 100).sum()


def test_cutout_origin_shifts_full_frame_coordinates() -> None:
    res = known_image()
    pre = preprocess_for_detection(res.image, box_size=32)
    out = detect_stars_opencv(pre, origin=(1000, 2000)).table
    np.testing.assert_allclose(out.x, out.x_local + 2000)
    np.testing.assert_allclose(out.y, out.y_local + 1000)
    dao = detect_stars_dao(pre, origin=(1000, 2000)).table
    np.testing.assert_allclose(dao.y - dao.y_local, 1000)


def test_detection_preserves_input() -> None:
    res = known_image()
    image = res.image.copy()
    image.flags.writeable = False
    pre = preprocess_for_detection(image, box_size=32)
    detect_stars_opencv(pre)
    detect_stars_dao(pre)
    np.testing.assert_array_equal(image, res.image)


def test_photometry_recovers_known_flux() -> None:
    res = known_image(sigma=3.0)
    valid = build_valid_mask(res.image)
    phot = aperture_photometry(
        res.image, KNOWN_X, KNOWN_Y, valid, aperture_radius=6.0, annulus_radii=(9.0, 14.0)
    )
    # Expected 1-sigma flux noise: star Poisson + aperture pixels (Poisson bkg + read noise),
    # plus the annulus background uncertainty.
    n_ap = np.pi * 6.0**2
    n_an = np.pi * (14.0**2 - 9.0**2)
    pix_var = 100.0 + 3.0**2
    sigma = np.sqrt(KNOWN_FLUX + n_ap * pix_var * (1.0 + n_ap / n_an))
    np.testing.assert_array_less(np.abs(phot.flux.to_numpy() - KNOWN_FLUX), 4.0 * sigma)
    assert abs(np.mean(phot.flux.to_numpy() / KNOWN_FLUX - 1.0)) < 0.03
    assert phot.reliable.all()
    np.testing.assert_allclose(phot.background, 100.0, atol=2.0)
    assert (phot.peak_pixel > phot.background).all()


def test_photometry_noise_free_is_exact() -> None:
    cfg = SyntheticConfig(shape=(64, 64), background=50.0, poisson=False)
    res = generate_synthetic_image(
        cfg, x=np.array([32.4]), y=np.array([31.7]), flux=np.array([5000.0])
    )
    phot = aperture_photometry(
        res.image,
        [32.4],
        [31.7],
        build_valid_mask(res.image),
        aperture_radius=7.0,
        annulus_radii=(10.0, 14.0),
    )
    assert phot.flux[0] == pytest.approx(5000.0, rel=2e-3)
    assert phot.rel_mag[0] == pytest.approx(0.0)


def test_photometry_flags_and_log_safety() -> None:
    img = np.full((60, 60), 10.0, dtype=np.float32)
    img[30, 30] += 500.0
    valid = np.ones(img.shape, dtype=bool)
    valid[40:, :] = False
    x = np.array([30.0, 2.0, 30.0, 30.0])
    y = np.array([30.0, 30.0, 45.0, 20.0])
    img[20, 30] = -1000.0  # source with negative flux
    phot = aperture_photometry(
        img, x, y, valid, aperture_radius=3.0, annulus_radii=(5.0, 8.0), saturation_level=400.0
    )
    assert phot.loc[0, "flag_saturated"] and not phot.loc[0, "reliable"]
    assert phot.loc[1, "flag_edge"]
    assert phot.loc[2, "flag_invalid"]
    assert phot.loc[3, "flag_nonpositive_flux"] and np.isnan(phot.loc[3, "rel_mag"])
    assert not np.isinf(phot.rel_mag.dropna()).any()
    with pytest.raises(ValueError):
        aperture_photometry(img, x, y, valid, aperture_radius=6.0, annulus_radii=(5.0, 8.0))


def test_relative_brightness_without_reliable_sources() -> None:
    import pandas as pd

    table = pd.DataFrame({"flux": [0.0, -3.0], "reliable": [False, False]})
    out = add_relative_brightness(table)
    assert out.rel_mag.isna().all() and out.rel_flux.isna().all()


def test_photometry_preserves_image() -> None:
    res = known_image()
    image = res.image.copy()
    image.flags.writeable = False
    aperture_photometry(image, KNOWN_X, KNOWN_Y, build_valid_mask(image))
    np.testing.assert_array_equal(image, res.image)
