"""Integration tests of the analysis, upload, laboratory and comparison endpoints."""

import io

import numpy as np
import pytest
from astropy.io import fits
from fastapi.testclient import TestClient
from PIL import Image

from stellix.api.main import create_app
from stellix.evaluation import run_synthetic_experiments, summarize_runs
from stellix.synthetic import SyntheticConfig, generate_synthetic_image


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Client with an empty data folder and result folder."""
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("STELLIX_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STELLIX_RESULTS_DIR", str(tmp_path / "results"))
    return TestClient(create_app())


def _fits_bytes(image: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    fits.PrimaryHDU(image.astype(np.float32)).writeto(buffer)
    return buffer.getvalue()


def test_sources_lists_synthetic_and_local(client, tmp_path) -> None:
    synth = generate_synthetic_image(SyntheticConfig(shape=(128, 128), n_stars=10, seed=1))
    (tmp_path / "data" / "demo.fits").write_bytes(_fits_bytes(synth.image))
    body = client.get("/api/sources").json()
    assert body["synthetic"]["id"] == "synthetic-demo"
    assert [s["name"] for s in body["local"]] == ["demo.fits"]
    assert body["max_upload_mb"] == 400
    detail = client.get("/api/sources/local:demo.fits").json()
    assert (detail["width"], detail["height"]) == (128, 128) and detail["has_weight"] is False


def test_unknown_source_is_404(client) -> None:
    assert client.get("/api/sources/local:missing.fits").status_code == 404
    assert client.get("/api/sources/nope/preview.png").status_code == 404


def test_synthetic_analysis_end_to_end(client) -> None:
    body = {
        "source_id": "synthetic-demo",
        "fwhm": 3.0,
        "region": {"mode": "full"},
        "aperture_radius": 4.5,
        "annulus_inner": 7.5,
        "annulus_outer": 12.0,
    }
    res = client.post("/api/analysis", json=body)
    assert res.status_code == 200, res.text
    out = res.json()
    assert set(out["tables"]) == {"opencv", "dao"} and out["shape"] == {"height": 512, "width": 512}
    assert len(out["tables"]["dao"]) > 50 and out["timings"]["dao"] > 0
    assert {s["key"] for s in out["stages"]} >= {"original", "background", "threshold"}
    stage = client.get(f"/api/analysis/{out['id']}/stages/original.png")
    image = Image.open(io.BytesIO(stage.content))
    assert image.size == (out["stage_size"]["width"], out["stage_size"]["height"])
    star = out["tables"]["dao"][0]
    cut = client.get(
        f"/api/analysis/{out['id']}/cutout.png", params={"x": star["x"], "y": star["y"], "half": 15}
    )
    assert Image.open(io.BytesIO(cut.content)).size == (31, 31)


def test_analysis_validation(client) -> None:
    bad_annulus = {
        "source_id": "synthetic-demo",
        "aperture_radius": 5,
        "annulus_inner": 4,
        "annulus_outer": 9,
    }
    assert client.post("/api/analysis", json=bad_annulus).status_code == 422
    assert (
        client.post(
            "/api/analysis", json={"source_id": "synthetic-demo", "n_sigma": 99}
        ).status_code
        == 422
    )
    tiny = {
        "source_id": "synthetic-demo",
        "region": {"mode": "crop", "size": 200, "y0": 500, "x0": 500},
    }
    assert client.post("/api/analysis", json=tiny).status_code == 422
    assert client.get("/api/analysis/unknown/stages/original.png").status_code == 404


def test_upload_valid_and_invalid(client) -> None:
    synth = generate_synthetic_image(SyntheticConfig(shape=(200, 200), n_stars=15, seed=3))
    ok = client.post(
        "/api/upload", params={"filename": "mine.fits"}, content=_fits_bytes(synth.image)
    )
    assert ok.status_code == 200 and ok.json()["kind"] == "upload"
    source_id = ok.json()["id"]
    run = client.post("/api/analysis", json={"source_id": source_id, "region": {"mode": "full"}})
    assert run.status_code == 200 and len(run.json()["tables"]["opencv"]) > 0
    assert (
        client.post("/api/upload", params={"filename": "x.png"}, content=b"abc").status_code == 415
    )
    fake = client.post(
        "/api/upload", params={"filename": "x.fits"}, content=b"not a fits file at all"
    )
    assert fake.status_code == 422
    assert client.post("/api/upload", params={"filename": "x.fits"}, content=b"").status_code == 422


def test_upload_size_limit(client, monkeypatch) -> None:
    monkeypatch.setattr("stellix.api.store.MAX_UPLOAD_BYTES", 1000)
    res = client.post(
        "/api/upload", params={"filename": "big.fits"}, content=b"SIMPLE" + b"0" * 2000
    )
    assert res.status_code == 413


def test_lab_metrics_are_consistent(client) -> None:
    res = client.post(
        "/api/lab", json={"n_stars": 40, "size": 256, "noise_level": "low", "seed": 5}
    )
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["n_truth"] == 40 == len(out["truth"])
    for method, data in out["methods"].items():
        m = data["metrics"]
        classes = [d["cls"] for d in data["detections"]]
        assert m["tp"] == classes.count("tp") and m["fp"] == classes.count("fp"), method
        assert m["fn"] == len(data["false_negatives"]) and m["tp"] + m["fn"] == 40
        assert 0 <= m["f1"] <= 1
    assert client.get(f"/api/lab/{out['id']}/image.png").status_code == 200
    custom = {"n_stars": 20, "size": 128, "noise_level": "custom", "custom_sigma": 12.0}
    assert client.post("/api/lab", json=custom).json()["noise_sigma"] == 12.0
    assert client.post("/api/lab", json={"n_stars": 1}).status_code == 422


def test_comparison_without_and_with_results(client, tmp_path) -> None:
    assert client.get("/api/comparison").json()["available"] is False
    runs = run_synthetic_experiments(seeds=(1, 2), n_timing_repeats=1)
    folder = tmp_path / "results"
    folder.mkdir()
    runs.to_csv(folder / "runs.csv", index=False)
    summarize_runs(runs).to_csv(folder / "summary.csv", index=False)
    body = client.get("/api/comparison").json()
    assert body["available"] and body["n_runs"] == len(runs) == len(body["runs"])
    assert len(body["summary"]) == 6 and body["real_m4"] is None


def test_black_point_darkens_sky_but_keeps_stars() -> None:
    from stellix.api.imaging import black_point

    rng = np.random.default_rng(0)
    gray = np.clip(rng.normal(128, 6, (64, 64)), 1, 255).astype(np.uint8)
    gray[30:33, 30:33] = 250
    out = black_point(gray)
    assert out.dtype == np.uint8 and out.shape == gray.shape
    assert np.median(out) < 30 and out[31, 31] > 200
    assert gray[31, 31] == 250  # the input is never modified
    assert (black_point(np.zeros((8, 8), np.uint8)) == 0).all()
