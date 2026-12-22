"""Tests for FITS reading, statistics and display normalisation.

All FITS files here are tiny synthetic files generated in a temporary
directory; they are NOT real astronomical data.
"""

from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

from stellix.image_io import (
    FitsFileNotFoundError,
    FitsReadError,
    UnsupportedImageError,
    check_integrity,
    compute_display_limits,
    compute_histogram,
    compute_image_statistics,
    list_hdus,
    normalize_for_display,
    read_fits_image,
    save_histogram,
    save_preview,
)


def make_fits(
    path: Path,
    sci: np.ndarray | None = None,
    *,
    with_wht_ctx: bool = True,
    primary_keys: dict | None = None,
    wcs: bool = True,
) -> Path:
    """Write a small SCI/WHT/CTX test file."""
    if sci is None:
        sci = np.arange(12, dtype=np.float32).reshape(3, 4) * 0.5
    primary = fits.PrimaryHDU()
    primary.header.update(
        primary_keys
        if primary_keys is not None
        else {
            "TELESCOP": "TESTSCOPE",
            "INSTRUME": "CAM",
            "DETECTOR": "CCD",
            "FILTER1": "F606W",
            "FILTER2": "CLEAR2L",
            "TARGNAME": "TEST-FIELD",
            "EXPTIME": 100.0,
            "DATE-OBS": "2020-01-01",
        }
    )
    sci_hdu = fits.ImageHDU(sci, name="SCI")
    sci_hdu.header["BUNIT"] = "ELECTRONS/S"
    if wcs:
        sci_hdu.header.update(
            {
                "CTYPE1": "RA---TAN",
                "CTYPE2": "DEC--TAN",
                "CRVAL1": 10.0,
                "CRVAL2": -20.0,
                "CRPIX1": 2.0,
                "CRPIX2": 1.5,
                "CD1_1": -1e-5,
                "CD1_2": 0.0,
                "CD2_1": 0.0,
                "CD2_2": 1e-5,
            }
        )
    hdus = [primary, sci_hdu]
    if with_wht_ctx:
        hdus.append(fits.ImageHDU(np.ones(sci.shape, dtype=np.float32), name="WHT"))
        hdus.append(fits.ImageHDU(np.ones(sci.shape, dtype=np.int32), name="CTX"))
    fits.HDUList(hdus).writeto(path, overwrite=True)
    return path


def test_read_valid_file(tmp_path: Path) -> None:
    image = read_fits_image(make_fits(tmp_path / "a.fits"))
    assert image.data.shape == (3, 4)
    assert (image.height, image.width) == (3, 4)
    assert image.data.dtype == np.float32
    assert image.data.dtype.isnative
    assert not image.data.flags.writeable
    assert image.data[2, 3] == pytest.approx(5.5)


def test_integer_precision_is_preserved(tmp_path: Path) -> None:
    sci = np.array([[0, 1], [65535, 12345]], dtype=np.uint16)
    image = read_fits_image(make_fits(tmp_path / "u16.fits", sci))
    assert image.data.dtype.kind in "iuf"
    np.testing.assert_array_equal(image.data, sci)


def test_sci_extension_selected_over_others(tmp_path: Path) -> None:
    image = read_fits_image(make_fits(tmp_path / "a.fits"))
    assert image.hdu_name == "SCI"
    assert image.hdu_index == 1
    assert [h.name for h in image.hdus] == ["PRIMARY", "SCI", "WHT", "CTX"]
    roles = {h.name: h.role for h in image.hdus}
    assert roles["WHT"] and roles["CTX"] and roles["PRIMARY"] is None


def test_explicit_extension(tmp_path: Path) -> None:
    path = make_fits(tmp_path / "a.fits")
    assert read_fits_image(path, "WHT").hdu_index == 2
    assert read_fits_image(path, 3).hdu_name == "CTX"
    assert read_fits_image(path, ("SCI", 1)).hdu_index == 1
    with pytest.raises(UnsupportedImageError):
        read_fits_image(path, "NOPE")


def test_falls_back_to_primary_image(tmp_path: Path) -> None:
    path = tmp_path / "primary.fits"
    fits.PrimaryHDU(np.ones((5, 6), dtype=np.float32)).writeto(path)
    image = read_fits_image(path)
    assert image.hdu_index == 0
    assert image.data.shape == (5, 6)


def test_metadata_extraction(tmp_path: Path) -> None:
    meta = read_fits_image(make_fits(tmp_path / "a.fits")).metadata
    assert meta.get("TELESCOP") == "TESTSCOPE"
    assert meta.get("EXPTIME") == 100.0
    assert meta.get("BUNIT") == "ELECTRONS/S"
    assert meta.get("FILTER") is None
    assert meta.effective_filter == "F606W"  # CLEAR2L is ignored
    assert meta.wcs is not None
    assert meta.wcs.ctype == ("RA---TAN", "DEC--TAN")
    assert meta.wcs.pixel_scale_arcsec[0] == pytest.approx(0.036)
    assert meta.to_dict()["keywords"]["TARGNAME"] == "TEST-FIELD"


def test_missing_metadata_is_none(tmp_path: Path) -> None:
    path = make_fits(tmp_path / "bare.fits", primary_keys={}, wcs=False)
    meta = read_fits_image(path).metadata
    assert all(meta.get(k) is None for k in ("TELESCOP", "INSTRUME", "EXPTIME", "DATE-OBS"))
    assert meta.get("BUNIT") == "ELECTRONS/S"
    assert meta.effective_filter is None
    assert meta.wcs is None


def test_invalid_path(tmp_path: Path) -> None:
    with pytest.raises(FitsFileNotFoundError):
        read_fits_image(tmp_path / "missing.fits")
    with pytest.raises(FitsReadError):
        read_fits_image(tmp_path)  # a directory
    with pytest.raises(FitsReadError):
        list_hdus(tmp_path / "missing.fits")


def test_corrupt_file(tmp_path: Path) -> None:
    garbage = tmp_path / "garbage.fits"
    garbage.write_bytes(b"this is definitely not a FITS file" * 100)
    with pytest.raises(FitsReadError):
        read_fits_image(garbage)
    empty = tmp_path / "empty.fits"
    empty.write_bytes(b"")
    with pytest.raises(FitsReadError):
        read_fits_image(empty)


def test_truncated_file(tmp_path: Path) -> None:
    good = make_fits(tmp_path / "good.fits", np.ones((100, 100), dtype=np.float32))
    truncated = tmp_path / "truncated.fits"
    truncated.write_bytes(good.read_bytes()[: 2880 * 3 + 100])
    with pytest.raises(FitsReadError):
        read_fits_image(truncated)


def test_unsupported_dimensions(tmp_path: Path) -> None:
    cube = tmp_path / "cube.fits"
    fits.PrimaryHDU(np.zeros((2, 3, 4), dtype=np.float32)).writeto(cube)
    with pytest.raises(UnsupportedImageError):
        read_fits_image(cube)
    no_image = tmp_path / "noimage.fits"
    fits.PrimaryHDU().writeto(no_image)
    with pytest.raises(UnsupportedImageError):
        read_fits_image(no_image)


def test_integrity_clean_and_trailing_garbage(tmp_path: Path) -> None:
    good = make_fits(tmp_path / "good.fits")
    assert check_integrity(good).ok
    bad = tmp_path / "bad.fits"
    bad.write_bytes(good.read_bytes() + b"\xef\xbf\xbd" * 5000)
    report = check_integrity(bad)
    assert not report.ok
    assert report.trailing_bytes > 0
    assert report.to_dict()["ok"] is False


def test_original_file_not_modified(tmp_path: Path) -> None:
    path = make_fits(tmp_path / "a.fits")
    before = path.read_bytes()
    read_fits_image(path)
    check_integrity(path)
    assert path.read_bytes() == before


def sample_with_invalid() -> np.ndarray:
    data = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, np.nan], [np.inf, -np.inf, 6.0]], dtype=np.float32)
    return data


def test_nan_inf_roundtrip_and_counts(tmp_path: Path) -> None:
    image = read_fits_image(make_fits(tmp_path / "n.fits", sample_with_invalid()))
    stats = compute_image_statistics(image.data)
    assert stats.n_nan == 1
    assert stats.n_inf == 2
    assert stats.n_nonfinite == 3
    assert stats.n_valid == 6


def test_statistics_values() -> None:
    stats = compute_image_statistics(sample_with_invalid())
    valid = np.array([1, 2, 3, 4, 5, 6], dtype=np.float64)
    assert (stats.width, stats.height, stats.n_pixels) == (3, 3, 9)
    assert stats.dtype == "float32"
    assert stats.min == 1.0 and stats.max == 6.0
    assert stats.mean == pytest.approx(valid.mean())
    assert stats.median == pytest.approx(3.5)
    assert stats.std == pytest.approx(valid.std())
    assert stats.n_valid + stats.n_nonfinite == stats.n_pixels


def test_statistics_with_coverage_mask() -> None:
    data = np.array([[0.0, 10.0], [20.0, 30.0]], dtype=np.float32)
    coverage = data > 0
    stats = compute_image_statistics(data, coverage_mask=coverage)
    assert stats.n_outside_coverage == 1
    assert stats.n_valid == 3
    assert stats.min == 10.0
    assert stats.mean == pytest.approx(20.0)
    with pytest.raises(ValueError):
        compute_image_statistics(data, coverage_mask=np.ones((3, 3), dtype=bool))


def test_statistics_errors() -> None:
    with pytest.raises(ValueError):
        compute_image_statistics(np.full((2, 2), np.nan, dtype=np.float32))
    with pytest.raises(ValueError):
        compute_image_statistics(np.zeros(5, dtype=np.float32))


def test_histogram_counts_valid_pixels_only() -> None:
    counts, edges = compute_histogram(sample_with_invalid(), bins=6, value_range=(1.0, 6.0))
    assert counts.sum() == 6
    assert len(edges) == 7


def test_normalization_does_not_modify_science_data() -> None:
    rng = np.random.default_rng(0)
    data = rng.normal(100.0, 5.0, size=(64, 64)).astype(np.float32)
    data[3, 3] = np.nan
    data.flags.writeable = False  # any in-place write would raise
    original = data.copy()
    for method in ("zscale", "percentile"):
        limits = compute_display_limits(data, method=method)
        for stretch in ("linear", "asinh"):
            display = normalize_for_display(data, limits, stretch=stretch)
            assert display.dtype == np.float32
            assert display.min() >= 0.0 and display.max() <= 1.0
            assert display[3, 3] == 0.0
            assert not np.shares_memory(display, data)
    np.testing.assert_array_equal(data, original)


def test_display_limits_and_errors() -> None:
    data = np.linspace(0, 1000, 10000, dtype=np.float32).reshape(100, 100)
    vmin, vmax = compute_display_limits(data, method="percentile", percentile=90)
    assert vmin == pytest.approx(50, abs=1) and vmax == pytest.approx(950, abs=1)
    with pytest.raises(ValueError):
        compute_display_limits(data, method="bogus")
    with pytest.raises(ValueError):
        normalize_for_display(data, (5.0, 5.0))
    with pytest.raises(ValueError):
        normalize_for_display(data, (0.0, 1.0), stretch="bogus")


def test_save_figures(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)
    data = rng.normal(10.0, 1.0, size=(32, 32)).astype(np.float32)
    display = normalize_for_display(data)
    preview = save_preview(display, tmp_path / "out" / "preview.png", "t")
    counts, edges = compute_histogram(data, bins=20)
    hist = save_histogram(counts, edges, tmp_path / "out" / "hist.png", "t")
    assert preview.stat().st_size > 0 and hist.stat().st_size > 0
