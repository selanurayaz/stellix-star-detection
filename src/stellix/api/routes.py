"""Analysis, upload, laboratory and comparison endpoints (thin layer over the engine)."""

import json
import math

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from stellix.api import store
from stellix.api.imaging import black_point, cutout_png, encode_png, to_png
from stellix.api.main_helpers import evaluation_files, find_local_fits, local_summary
from stellix.api.schemas import AnalysisRequest, LabRequest
from stellix.evaluation import evaluate_detection
from stellix.image_io import FitsReadError
from stellix.photometry import FLAG_COLUMNS
from stellix.synthetic import NOISE_LEVELS, SyntheticConfig, generate_synthetic_image
from stellix.ui import pipeline

router = APIRouter(prefix="/api")

PREVIEW_MAX = 900
DARKENED_STAGES = {"original", "gaussian", "median"}  # image-like previews: sky shown black
STAGE_KEYS = {
    "Orijinal": "original",
    "Gaussian": "gaussian",
    "Median": "median",
    "Arka plan modeli": "background",
    "Arka planı çıkarılmış": "subtracted",
    "Eşiklenmiş": "threshold",
}
TABLE_COLUMNS = [
    "id", "x", "y", "flux", "background", "peak_pixel", "rel_flux", "rel_mag",
    "reliable", *FLAG_COLUMNS, "artifact_suspect",
]  # fmt: skip
PNG_HEADERS = {"Cache-Control": "no-store"}


def _records(df: pd.DataFrame, columns: list[str]) -> list[dict]:
    """DataFrame rows as JSON-safe dicts (NaN/inf become null)."""
    return json.loads(df[columns].to_json(orient="records"))


def _clean(values: dict) -> dict:
    return {
        k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in values.items()
    }


def _get_source(source_id: str) -> store.Source:
    cached = store.sources.get(source_id)
    if isinstance(cached, store.Source):
        return cached
    if source_id == store.SYNTHETIC_DEMO_ID:
        return store.synthetic_demo()
    if source_id.startswith("local:"):
        name = source_id.removeprefix("local:")
        path = next((p for p in find_local_fits() if p.name == name), None)
        if path is not None:
            try:
                with store.ENGINE_LOCK:
                    src = store.read_source(path, source_id, path.name, "real")
            except FitsReadError as exc:
                raise HTTPException(422, f"Dosya okunamadı: {exc}") from exc
            store.sources.put(source_id, src)
            return src
    raise HTTPException(404, "Kaynak bulunamadı; yeniden seçin veya yükleyin.")


def _source_json(src: store.Source) -> dict:
    h, w = src.data.shape
    stride = max(1, math.ceil(max(h, w) / PREVIEW_MAX))
    if (h, w) == (4251, 4224):
        y0, x0 = 1700, 100  # the crop used throughout the project's real-data experiments
    else:
        y0, x0 = max((h - 1000) // 2, 0), max((w - 1000) // 2, 0)
    return {
        "id": src.id,
        "label": src.label,
        "kind": src.kind,
        "width": w,
        "height": h,
        "dtype": str(src.data.dtype),
        "has_weight": src.weight is not None,
        "metadata": src.metadata,
        "default_fwhm": src.default_fwhm,
        "preview": {
            "stride": stride,
            "width": math.ceil(w / stride),
            "height": math.ceil(h / stride),
        },
        "default_region": {
            "y0": int(y0),
            "x0": int(x0),
            "size": 1000 if max(h, w) > 1500 else min(h, w),
        },
    }


@router.get("/sources")
def list_sources() -> dict:
    """List local FITS files (headers only) and the synthetic demo."""
    local = []
    for path in find_local_fits():
        try:
            info = local_summary(path)
        except (OSError, ValueError):
            continue
        local.append({"id": f"local:{path.name}", "name": path.name, **info})
    return {
        "local": local,
        "synthetic": {"id": store.SYNTHETIC_DEMO_ID, "name": "Sentetik demo (512×512, seed 2024)"},
        "max_upload_mb": store.MAX_UPLOAD_BYTES // (1024 * 1024),
    }


@router.get("/sources/{source_id}")
async def source_detail(source_id: str) -> dict:
    """Load a source (cached) and describe it."""
    return _source_json(await run_in_threadpool(_get_source, source_id))


@router.get("/sources/{source_id}/preview.png")
async def source_preview(source_id: str) -> Response:
    """Display-only, down-sampled preview of a whole source image."""

    def build() -> bytes:
        src = _get_source(source_id)
        stride = _source_json(src)["preview"]["stride"]
        return to_png(np.array(src.data[::stride, ::stride], dtype=np.float32))

    data = await run_in_threadpool(build)
    return Response(data, media_type="image/png", headers={"Cache-Control": "max-age=600"})


@router.post("/upload")
async def upload(request: Request, filename: str = "upload.fits") -> dict:
    """Receive a raw FITS body (streamed, size-limited), validate and load it."""
    if not filename.lower().endswith(store.FITS_SUFFIXES):
        raise HTTPException(415, "Yalnızca .fits, .fit veya .fts dosyaları kabul edilir.")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > store.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Dosya 400 MB sınırını aşıyor.")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > store.MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Dosya 400 MB sınırını aşıyor.")
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(422, "Dosya boş.")

    def work() -> store.Source:
        with store.ENGINE_LOCK:
            return store.save_upload_and_read(chunks, filename)

    try:
        src = await run_in_threadpool(work)
    except FitsReadError as exc:
        raise HTTPException(422, f"Geçersiz FITS dosyası: {exc}") from exc
    except (OSError, ValueError, MemoryError) as exc:
        raise HTTPException(422, f"Dosya okunamadı: {exc}") from exc
    return _source_json(src)


def _region(src: store.Source, req: AnalysisRequest) -> tuple[slice, slice]:
    h, w = src.data.shape
    if req.region.mode == "full":
        return slice(0, h), slice(0, w)
    r = req.region
    ys, xs = slice(r.y0, min(r.y0 + r.size, h)), slice(r.x0, min(r.x0 + r.size, w))
    if ys.stop - ys.start < 64 or xs.stop - xs.start < 64:
        raise HTTPException(422, "Seçilen kesit çok küçük (en az 64 × 64 piksel).")
    return ys, xs


def _analysis_json(analysis_id: str, res: pipeline.AnalysisResult) -> dict:
    h, w = res.shape
    rows = math.ceil(h / res.stride)
    cols = math.ceil(w / res.stride)
    return {
        "id": analysis_id,
        "label": res.label,
        "kind": res.kind,
        "origin": {"y": res.origin[0], "x": res.origin[1]},
        "shape": {"height": h, "width": w},
        "stride": res.stride,
        "stage_size": {"width": cols, "height": rows},
        "stages": [
            {"key": key, "label": name} for name, key in STAGE_KEYS.items() if name in res.stages
        ],
        "timings": {k: round(v, 4) for k, v in res.timings.items()},
        "noise": res.noise,
        "n_valid": res.n_valid,
        "notes": res.notes,
        "params": {
            "n_sigma": res.params.n_sigma,
            "fwhm": res.params.fwhm,
            "aperture_radius": res.params.aperture_radius,
            "annulus": list(res.params.annulus),
            "gaussian_sigma": res.params.gaussian_sigma,
            "box_size": res.params.box_size,
        },
        "tables": {m: _records(t, TABLE_COLUMNS) for m, t in res.tables.items()},
    }


@router.post("/analysis")
async def run_analysis(req: AnalysisRequest) -> dict:
    """Run preprocessing, detection and photometry on the selected region."""

    def work() -> dict:
        src = _get_source(req.source_id)
        ys, xs = _region(src, req)
        params = pipeline.AnalysisParams(
            tuple(dict.fromkeys(req.methods)),
            req.n_sigma,
            req.fwhm,
            req.gaussian_sigma,
            req.box_size,
            req.aperture_radius,
            (req.annulus_inner, req.annulus_outer),
        )
        # Views into the shared read-only arrays; the engine never writes to them.
        image = src.data[ys, xs]
        weight = None if src.weight is None else src.weight[ys, xs]
        with store.ENGINE_LOCK:
            res = pipeline.analyze(image, weight, (ys.start, xs.start), params, src.label, src.kind)
        analysis_id = store.new_id()
        store.analyses.put(analysis_id, store.StoredAnalysis(res, src.id, ys, xs))
        return _analysis_json(analysis_id, res)

    try:
        return await run_in_threadpool(work)
    except (ValueError, MemoryError) as exc:
        raise HTTPException(422, f"Analiz başarısız: {exc}") from exc


def _get_analysis(analysis_id: str) -> store.StoredAnalysis:
    item = store.analyses.get(analysis_id)
    if not isinstance(item, store.StoredAnalysis):
        raise HTTPException(404, "Analiz oturumu bulunamadı; analizi yeniden başlatın.")
    return item


@router.get("/analysis/{analysis_id}/stages/{key}.png")
def stage_image(analysis_id: str, key: str) -> Response:
    """Display-only preview of one preprocessing stage."""
    item = _get_analysis(analysis_id)
    for name, array in item.result.stages.items():
        if STAGE_KEYS[name] == key:
            if key in DARKENED_STAGES:
                array = black_point(array)
            return Response(encode_png(array), media_type="image/png", headers=PNG_HEADERS)
    raise HTTPException(404, "Bilinmeyen aşama.")


@router.get("/analysis/{analysis_id}/cutout.png")
def cutout(analysis_id: str, x: float, y: float, half: int = 20) -> Response:
    """Zoomed display cut-out of the original image around a full-frame position."""
    item = _get_analysis(analysis_id)
    src = _get_source(item.source_id)
    data = cutout_png(src.data, x, y, max(5, min(half, 60)))
    return Response(data, media_type="image/png", headers=PNG_HEADERS)


def _lab_json(lab_id: str, cfg: SyntheticConfig, synth, res, evals) -> dict:
    truth = synth.truth
    methods = {}
    for method, ev in evals.items():
        table = res.tables[method]
        tp_ids = set(ev.matches.det_id.tolist())
        fp_ids = {int(i) for i in ev.false_positive_ids}
        det = _records(table, ["id", "x", "y", "flux", "rel_mag"])
        for row in det:
            row["cls"] = "tp" if row["id"] in tp_ids else "fp" if row["id"] in fp_ids else "other"
        methods[method] = {
            "detections": det,
            "false_negatives": [int(i) for i in ev.false_negative_ids],
            "metrics": _clean(
                {k: (float(v) if v is not None else None) for k, v in ev.metrics.items()}
            ),
            "detect_seconds": res.timings[method],
            "total_seconds": res.timings["preprocess"] + res.timings[method],
        }
    return {
        "id": lab_id,
        "size": cfg.shape[0],
        "n_truth": len(truth),
        "noise_sigma": cfg.gaussian_sigma,
        "preprocess_seconds": res.timings["preprocess"],
        "truth": _records(truth, ["id", "x", "y", "flux", "peak_amplitude", "fwhm"]),
        "methods": methods,
    }


@router.post("/lab")
async def run_lab(req: LabRequest) -> dict:
    """Generate a synthetic star field, run both detectors and score them against the truth."""

    def work() -> dict:
        sigma = req.custom_sigma if req.noise_level == "custom" else NOISE_LEVELS[req.noise_level]
        cfg = SyntheticConfig(
            shape=(req.size, req.size),
            n_stars=req.n_stars,
            fwhm=req.fwhm,
            gaussian_sigma=float(sigma),
            seed=req.seed,
        )
        with store.ENGINE_LOCK:
            synth = generate_synthetic_image(cfg)
            ap, annulus = pipeline.default_apertures(req.fwhm)
            params = pipeline.AnalysisParams(
                n_sigma=req.n_sigma,
                fwhm=req.fwhm,
                gaussian_sigma=req.fwhm / 2.0,
                aperture_radius=ap,
                annulus=annulus,
            )
            res = pipeline.analyze(
                synth.image,
                None,
                (0, 0),
                params,
                "Sentetik laboratuvar",
                "synthetic",
                preview_max=1024,
            )
        evals = {m: evaluate_detection(synth.truth, t) for m, t in res.tables.items()}
        lab_id = store.new_id()
        store.labs.put(lab_id, res)
        return _lab_json(lab_id, cfg, synth, res, evals) | {"stride": res.stride}

    try:
        return await run_in_threadpool(work)
    except (ValueError, MemoryError) as exc:
        raise HTTPException(422, f"Çalıştırma başarısız: {exc}") from exc


@router.get("/lab/{lab_id}/image.png")
def lab_image(lab_id: str) -> Response:
    """Display-only synthetic image of a laboratory run."""
    res = store.labs.get(lab_id)
    if not isinstance(res, pipeline.AnalysisResult):
        raise HTTPException(404, "Deney bulunamadı; yeniden çalıştırın.")
    image = black_point(res.stages["Orijinal"])
    return Response(encode_png(image), media_type="image/png", headers=PNG_HEADERS)


@router.get("/comparison")
def comparison() -> dict:
    """Return the saved benchmark: summary, per-run rows and the real-M4 candidate counts."""
    files = evaluation_files()
    if files is None:
        return {"available": False, "command": "python scripts/run_evaluation.py"}
    summary, runs, info = files
    real = (info or {}).get("real_m4")
    return {
        "available": True,
        "n_runs": len(runs),
        "seeds_per_level": int(summary.n_runs.iloc[0]),
        "summary": json.loads(summary.to_json(orient="records")),
        "runs": json.loads(runs.to_json(orient="records")),
        "real_m4": real,
    }
