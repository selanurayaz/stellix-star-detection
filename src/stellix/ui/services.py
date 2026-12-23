"""Data access for the UI: local files, uploads, cached previews and saved results."""

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from astropy.io import fits

from stellix.image_io import (
    FitsMetadata,
    FitsReadError,
    check_integrity,
    read_fits_image,
)
from stellix.image_io.fits_reader import extract_metadata

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def data_dir() -> Path:
    """Directory scanned for local FITS files (override with ``STELLIX_DATA_DIR``)."""
    return Path(os.environ.get("STELLIX_DATA_DIR", PROJECT_ROOT / "data" / "raw"))


def results_dir() -> Path:
    """Directory with the saved evaluation results (override with ``STELLIX_RESULTS_DIR``)."""
    return Path(os.environ.get("STELLIX_RESULTS_DIR", PROJECT_ROOT / "results" / "evaluation"))


@dataclass(frozen=True)
class SourceData:
    """An image ready for analysis (``data`` is read-only and never copied)."""

    label: str
    kind: str  # "real", "upload" or "synthetic"
    data: np.ndarray
    weight: np.ndarray | None
    metadata: FitsMetadata | None
    default_fwhm: float = 2.5


def list_local_fits() -> list[Path]:
    """Return the FITS files found in the data directory."""
    folder = data_dir()
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in (".fits", ".fit", ".fts"))


def _stamp(path: Path) -> float:
    return path.stat().st_mtime


@st.cache_resource(show_spinner="FITS dosyası okunuyor...")
def _load_local(path: str, mtime: float) -> SourceData:
    """Read SCI (and WHT when present) once; the arrays are shared, not copied."""
    image = read_fits_image(path)
    try:
        weight = read_fits_image(path, "WHT").data
    except FitsReadError:
        weight = None
    return SourceData(Path(path).name, "real", image.data, weight, image.metadata)


def load_local(path: Path) -> SourceData:
    """Load a local FITS file (cached by path and modification time)."""
    return _load_local(str(path), _stamp(path))


def load_upload(uploaded) -> SourceData:
    """Read an uploaded FITS file via a temporary file that is removed afterwards.

    Raises:
        FitsReadError: The upload is not a readable, intact FITS image.

    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "upload.fits"
        path.write_bytes(uploaded.getbuffer())
        report = check_integrity(path, verify_checksums=False)
        if not report.ok:
            raise FitsReadError("Dosya bütünlük denetimini geçemedi: " + "; ".join(report.problems))
        image = read_fits_image(path)
        try:
            weight = read_fits_image(path, "WHT").data
        except FitsReadError:
            weight = None
    return SourceData(uploaded.name, "upload", image.data, weight, image.metadata)


@st.cache_data(show_spinner=False)
def header_summary(path: str, mtime: float) -> dict:
    """Return key metadata, shape, file size and pixel scale of a FITS file (headers only)."""
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        meta = extract_metadata(hdul[0].header, hdul[index].header)
        shape = [int(n) for n in hdul[index].shape]
    scale = meta.wcs.pixel_scale_arcsec[0] if meta.wcs else None
    return {
        "keywords": meta.keywords,
        "filter": meta.effective_filter,
        "shape": shape,
        "size_mb": Path(path).stat().st_size / 1e6,
        "pixel_scale": scale,
    }


@st.cache_data(show_spinner=False)
def preview_array(path: str, mtime: float, stride: int) -> np.ndarray:
    """Return a strided (down-sampled) copy of the SCI image for previews only."""
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        return np.array(hdul[index].data[::stride, ::stride], dtype=np.float32)


def load_results() -> dict | None:
    """Load the saved evaluation tables, or ``None`` if the experiment was not run."""
    folder = results_dir()
    summary, runs = folder / "summary.csv", folder / "runs.csv"
    if not (summary.is_file() and runs.is_file()):
        return None
    info_path = folder / "real_and_run_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.is_file() else None
    return {"summary": pd.read_csv(summary), "runs": pd.read_csv(runs), "info": info}
