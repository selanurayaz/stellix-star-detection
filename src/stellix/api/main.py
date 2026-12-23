"""FastAPI application exposing the STELLIX engine to the React frontend.

Run with ``uvicorn stellix.api.main:app --port 8000``. The overview data, source and
upload handling, analysis, laboratory and comparison endpoints live in ``routes``; heavy
work is delegated to the unchanged scientific engine.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.io import fits
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

import stellix
from stellix.api.imaging import to_png
from stellix.api.main_helpers import PROJECT_ROOT, find_local_fits, results_dir
from stellix.api.routes import router
from stellix.image_io.fits_reader import extract_metadata
from stellix.synthetic import SyntheticConfig, generate_synthetic_image

SYNTHETIC_SAMPLE = SyntheticConfig(gaussian_sigma=8.0, seed=2024)
REAL_PREVIEW_STRIDE = 4


def find_real_fits() -> Path | None:
    """Return the first local FITS file, or ``None``."""
    files = find_local_fits()
    return files[0] if files else None


def dataset_info(path: Path) -> dict:
    """Read key observation metadata of a FITS file from its headers only."""
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        meta = extract_metadata(hdul[0].header, hdul[index].header)
        height, width = (int(n) for n in hdul[index].shape)
    kw = meta.keywords
    return {
        "available": True,
        "file": path.name,
        "telescope": kw.get("TELESCOP"),
        "instrument": kw.get("INSTRUME"),
        "detector": kw.get("DETECTOR"),
        "filter": meta.effective_filter,
        "target": kw.get("TARGNAME"),
        "exposure_s": kw.get("EXPTIME"),
        "unit": kw.get("BUNIT"),
        "width": width,
        "height": height,
        "n_pixels": width * height,
        "pixel_scale_arcsec": meta.wcs.pixel_scale_arcsec[0] if meta.wcs else None,
        "size_mb": round(path.stat().st_size / 1e6, 1),
    }


def evaluation_info() -> dict:
    """Summarise the saved evaluation experiment (no numbers are invented when missing)."""
    folder = results_dir()
    summary_path, runs_path = folder / "summary.csv", folder / "runs.csv"
    if not (summary_path.is_file() and runs_path.is_file()):
        return {"available": False, "command": "python scripts/run_evaluation.py"}
    summary = pd.read_csv(summary_path)
    runs = pd.read_csv(runs_path)
    levels = []
    for level, group in summary.groupby("level", sort=False):
        methods = {
            row.method: {
                "precision": row.precision_mean,
                "recall": row.recall_mean,
                "f1": row.f1_mean,
                "f1_std": row.f1_std,
                "pos_rmse": row.pos_rmse_mean,
                "detect_ms": 1000 * row.detect_seconds_mean,
            }
            for row in group.itertuples()
        }
        levels.append(
            {"level": level, "noise_sigma": float(group.noise_sigma.iloc[0]), "methods": methods}
        )
    info_path = folder / "real_and_run_info.json"
    real = None
    if info_path.is_file():
        real = json.loads(info_path.read_text(encoding="utf-8")).get("real_m4")
    return {
        "available": True,
        "n_runs": len(runs),
        "seeds_per_level": int(summary.n_runs.iloc[0]),
        "levels": levels,
        "real_candidates": None if real is None else real["methods"],
    }


@lru_cache(maxsize=4)
def _real_png(path: str, mtime: float) -> bytes:
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        small = np.array(hdul[index].data[::REAL_PREVIEW_STRIDE, ::REAL_PREVIEW_STRIDE], np.float32)
    return to_png(small)


@lru_cache(maxsize=1)
def _synthetic_png() -> bytes:
    return to_png(generate_synthetic_image(SYNTHETIC_SAMPLE).image)


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    api = FastAPI(title="STELLIX API", version=stellix.__version__)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    api.include_router(router)

    @api.get("/api/health")
    def health() -> dict:
        """Return a liveness answer."""
        return {"status": "ok", "version": stellix.__version__}

    @api.get("/api/overview")
    def overview() -> dict:
        """Return real dataset metadata, the synthetic sample and saved evaluation statistics."""
        path = find_real_fits()
        try:
            dataset = dataset_info(path) if path else {"available": False}
        except (OSError, ValueError):
            dataset = {"available": False, "error": "FITS file could not be read"}
        cfg = SYNTHETIC_SAMPLE
        return {
            "dataset": dataset,
            "synthetic": {
                "width": cfg.shape[1],
                "height": cfg.shape[0],
                "n_stars": cfg.n_stars,
                "noise_sigma": cfg.gaussian_sigma,
                "seed": cfg.seed,
                "fwhm": cfg.fwhm,
            },
            "evaluation": evaluation_info(),
        }

    @api.get("/api/previews/{kind}")
    def preview(kind: str) -> Response:
        """Return a PNG preview of the real (``real``) or synthetic sample image."""
        if kind == "synthetic":
            data = _synthetic_png()
        elif kind == "real":
            path = find_real_fits()
            if path is None:
                raise HTTPException(404, "No local FITS file found")
            try:
                data = _real_png(str(path), path.stat().st_mtime)
            except (OSError, ValueError) as exc:
                raise HTTPException(422, f"FITS file could not be read: {exc}") from exc
        else:
            raise HTTPException(404, "Unknown preview kind")
        return Response(data, media_type="image/png", headers={"Cache-Control": "max-age=300"})

    dist = PROJECT_ROOT / "web" / "dist"
    if dist.is_dir():  # serve the production build from the same process
        api.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @api.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            """Serve built frontend files, falling back to ``index.html`` for client routes."""
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return api


app = create_app()
