"""File-system helpers shared by the API modules (data and result locations)."""

import json
import os
from pathlib import Path

import pandas as pd
from astropy.io import fits

from stellix.image_io.fits_reader import extract_metadata

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def data_dir() -> Path:
    """Directory scanned for FITS files (override with ``STELLIX_DATA_DIR``)."""
    return Path(os.environ.get("STELLIX_DATA_DIR", PROJECT_ROOT / "data" / "raw"))


def results_dir() -> Path:
    """Directory with saved evaluation results (override with ``STELLIX_RESULTS_DIR``)."""
    return Path(os.environ.get("STELLIX_RESULTS_DIR", PROJECT_ROOT / "results" / "evaluation"))


def find_local_fits() -> list[Path]:
    """Return the FITS files found in the data directory."""
    folder = data_dir()
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in (".fits", ".fit", ".fts"))


def local_summary(path: Path) -> dict:
    """Shape, size and filter of a FITS file, read from the headers only."""
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        meta = extract_metadata(hdul[0].header, hdul[index].header)
        height, width = (int(n) for n in hdul[index].shape)
    return {
        "width": width,
        "height": height,
        "size_mb": round(path.stat().st_size / 1e6, 1),
        "filter": meta.effective_filter,
        "target": meta.keywords.get("TARGNAME"),
    }


def evaluation_files() -> tuple[pd.DataFrame, pd.DataFrame, dict | None] | None:
    """Load the saved summary, runs and info, or ``None`` if the experiment was not run."""
    folder = results_dir()
    summary_path, runs_path = folder / "summary.csv", folder / "runs.csv"
    if not (summary_path.is_file() and runs_path.is_file()):
        return None
    info_path = folder / "real_and_run_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.is_file() else None
    return pd.read_csv(summary_path), pd.read_csv(runs_path), info
