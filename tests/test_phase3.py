"""Tests for synthetic image generation and preprocessing (synthetic data only)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from astropy.io import fits

from stellix.preprocessing import (
    build_valid_mask,
    estimate_background,
    estimate_noise,
    gaussian_filter_masked,
    median_filter_masked,
    morphological_open_close,
    preprocess_for_detection,
    threshold_image,
)
from stellix.synthetic import (
    NOISE_LEVELS,
    SyntheticConfig,
    generate_synthetic_image,
    render_stars,
    save_synthetic,
)

# ---------------------------------------------------------------- synthetic


def test_default_size_and_reproducibility() -> None:
    a = generate_synthetic_image(SyntheticConfig(gaussian_sigma=5.0, seed=42))
    b = generate_synthetic_image(SyntheticConfig(gaussian_sigma=5.0, seed=42))
    c = generate_synthetic_image(SyntheticConfig(gaussian_sigma=5.0, seed=43))
    assert a.image.shape == (512, 512)
    np.testing.assert_array_equal(a.image, b.image)
    pd.testing.assert_frame_equal(a.truth, b.truth)
    assert not np.array_equal(a.image, c.image)


def test_ground_truth_matches_rendered_flux_and_position() -> None:
    cfg = SyntheticConfig(shape=(64, 64), n_stars=1, fwhm=3.0, background=0.0, poisson=False)
    res = generate_synthetic_image(
        cfg, x=np.array([30.3]), y=np.array([20.7]), flux=np.array([1000.0])
    )
    assert res.clean.sum() == pytest.approx(1000.0, rel=1e-3)
    yy, xx = np.indices(res.clean.shape)
    cx = (res.clean * xx).sum() / res.clean.sum()
    cy = (res.clean * yy).sum() / res.clean.sum()
    assert cx == pytest.approx(30.3, abs=0.01) and cy == pytest.approx(20.7, abs=0.01)
    row = res.truth.iloc[0]
    assert (row.x, row.y, row.flux) == (30.3, 20.7, 1000.0)
    assert res.clean.max() == pytest.approx(row.peak_amplitude, rel=0.15)


def test_random_truth_within_bounds() -> None:
    cfg = SyntheticConfig(n_stars=50, flux_range=(100.0, 1000.0), edge_margin=10.0)
    t = generate_synthetic_image(cfg).truth
    assert len(t) == 50
    assert t.x.between(10, 501).all() and t.y.between(10, 501).all()
    assert t.flux.between(100, 1000).all()


def test_fwhm_of_rendered_star() -> None:
    img = render_stars((41, 41), np.array([20.0]), np.array([20.0]), np.array([1.0]), fwhm=6.0)
    profile = img[20]
    assert (profile >= profile.max() / 2).sum() in (6, 7)  # FWHM = 6 pixels


def test_noise_parameters() -> None:
    cfg = SyntheticConfig(n_stars=0, background=400.0, gaussian_sigma=0.0, poisson=True)
    poisson = generate_synthetic_image(cfg).image
    assert poisson.mean() == pytest.approx(400.0, abs=0.5)
    assert poisson.std() == pytest.approx(20.0, rel=0.03)  # sqrt(400)
    gauss = generate_synthetic_image(
        SyntheticConfig(n_stars=0, background=400.0, gaussian_sigma=7.0, poisson=False)
    ).image
    assert gauss.std() == pytest.approx(7.0, rel=0.03)
    both = SyntheticConfig(n_stars=0, background=400.0, gaussian_sigma=15.0)
    assert generate_synthetic_image(both).image.std() == pytest.approx(
        both.background_noise, rel=0.03
    )
    quiet = generate_synthetic_image(SyntheticConfig(n_stars=0, poisson=False)).image
    assert quiet.std() == 0.0
    assert NOISE_LEVELS["low"] < NOISE_LEVELS["medium"] < NOISE_LEVELS["high"]


def test_invalid_parameters() -> None:
    with pytest.raises(ValueError):
        generate_synthetic_image(SyntheticConfig(fwhm=0))
    with pytest.raises(ValueError):
        generate_synthetic_image(x=np.array([1.0]))


def test_save_synthetic(tmp_path: Path) -> None:
    res = generate_synthetic_image(SyntheticConfig(shape=(64, 64), n_stars=5, gaussian_sigma=3.0))
    paths = save_synthetic(res, tmp_path, "demo")
    assert all(p.exists() for p in paths.values())
    with fits.open(paths["fits"]) as hdul:
        assert hdul[0].header["SYNTH"] is True
        np.testing.assert_array_equal(hdul[0].data, res.image)
    saved = pd.read_csv(paths["csv"])
    assert list(saved.columns[:4]) == ["id", "x", "y", "flux"]
    np.testing.assert_allclose(saved.flux, res.truth.flux)


# ------------------------------------------------------------ preprocessing


def noisy_image(seed: int = 0, size: int = 128) -> np.ndarray:
    return np.random.default_rng(seed).normal(50.0, 3.0, (size, size)).astype(np.float32)


def test_valid_mask_uses_nan_inf_and_weight() -> None:
    img = np.ones((3, 3), dtype=np.float32)
    img[0, 0], img[0, 1] = np.nan, np.inf
    wht = np.ones((3, 3), dtype=np.float32)
    wht[2, 2] = 0.0
    wht[2, 1] = np.nan
    mask = build_valid_mask(img, wht)
    assert mask.sum() == 5
    assert not mask[0, 0] and not mask[0, 1] and not mask[2, 2] and not mask[2, 1]
    with pytest.raises(ValueError):
        build_valid_mask(img, np.ones((2, 2)))


def test_gaussian_filter_reduces_noise_and_ignores_nan() -> None:
    img = noisy_image()
    img[40:50, 40:50] = np.nan
    valid = build_valid_mask(img)
    out = gaussian_filter_masked(img, 2.0, valid)
    assert np.isnan(out[~valid]).all()
    assert np.isfinite(out[valid]).all()  # NaNs did not spread to neighbours
    assert out[valid].std() < 0.5 * img[valid].std()
    assert out[valid].mean() == pytest.approx(50.0, abs=0.3)


def test_median_filter_removes_outlier_without_nan_spread() -> None:
    img = np.full((32, 32), 10.0, dtype=np.float32)
    img[16, 16] = 1e6
    img[5, 5] = np.nan
    valid = build_valid_mask(img)
    out = median_filter_masked(img, 3, valid)
    assert out[16, 16] == 10.0
    assert np.isnan(out[5, 5]) and np.isfinite(out[valid]).all()
    assert np.nanmax(out) == 10.0


def test_background_estimation_and_subtraction() -> None:
    size = 256
    yy, xx = np.indices((size, size))
    gradient = 100.0 + 0.1 * xx + 0.05 * yy
    img = (gradient + np.random.default_rng(1).normal(0, 2.0, (size, size))).astype(np.float32)
    img[100:104, 100:104] += 5000.0  # a bright source must not bias the background
    valid = np.ones_like(img, dtype=bool)
    model = estimate_background(img, valid, box_size=32)
    resid = (img - model.background)[valid]
    assert abs(np.median(resid)) < 0.3
    assert model.background[102, 102] == pytest.approx(gradient[102, 102], abs=1.5)
    assert model.rms.mean() == pytest.approx(2.0, rel=0.15)


def test_background_handles_invalid_region() -> None:
    img = noisy_image(size=128)
    img[:, 64:] = np.nan
    valid = build_valid_mask(img)
    model = estimate_background(img, valid, box_size=32)
    assert np.isfinite(model.background).all() and np.isfinite(model.rms).all()
    with pytest.raises(ValueError):
        estimate_background(img, np.zeros_like(valid), box_size=32)


def test_noise_estimate_robust_to_stars() -> None:
    cfg = SyntheticConfig(n_stars=60, background=0.0, poisson=False, gaussian_sigma=4.0, seed=3)
    res = generate_synthetic_image(cfg)
    valid = np.ones(res.image.shape, dtype=bool)
    assert estimate_noise(res.image, valid) == pytest.approx(4.0, rel=0.1)
    assert res.image.std() > 4.5  # unclipped std is biased by stars
    with pytest.raises(ValueError):
        estimate_noise(res.image, ~valid)


def test_threshold_scalar_map_and_invalid() -> None:
    img = np.array([[1.0, 10.0], [np.nan, 10.0]], dtype=np.float32)
    valid = np.array([[True, True], [True, False]])
    assert threshold_image(img, 1.0, 5.0, valid).tolist() == [[False, True], [False, False]]
    rms_map = np.array([[1.0, 1.0], [1.0, 1.0]]) * np.array([[1.0, 3.0], [1.0, 1.0]])
    assert threshold_image(img, rms_map, 5.0, valid).tolist() == [[False, False], [False, False]]


def test_morphology_removes_single_pixels_only() -> None:
    mask = np.zeros((20, 20), dtype=bool)
    mask[2, 2] = True
    mask[10:14, 10:14] = True
    out = morphological_open_close(mask, open_iterations=1)
    assert not out[2, 2] and out[11, 11]
    np.testing.assert_array_equal(morphological_open_close(mask, 0, 0), mask)


def test_pipeline_finds_injected_stars_and_keeps_original() -> None:
    cfg = SyntheticConfig(
        shape=(256, 256), n_stars=15, gaussian_sigma=5.0, seed=7, flux_range=(5000.0, 20000.0)
    )
    res = generate_synthetic_image(cfg)
    image = res.image.copy()
    image.flags.writeable = False  # any in-place change would raise
    wht = np.ones_like(image)
    wht[:, :20] = 0.0
    out = preprocess_for_detection(image, wht, box_size=32)
    np.testing.assert_array_equal(image, res.image)
    assert not out.threshold_mask[:, :20].any()  # outside coverage never selected
    for x, y in zip(res.truth.x, res.truth.y, strict=True):
        if x >= 25:
            assert out.threshold_mask[int(round(y)), int(round(x))]
    false_fraction = out.threshold_mask.mean()
    assert 0 < false_fraction < 0.05
