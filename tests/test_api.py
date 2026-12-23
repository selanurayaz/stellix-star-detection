"""Tests of the FastAPI service (no large FITS file required)."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from stellix.api.main import create_app
from stellix.evaluation import run_synthetic_experiments, summarize_runs


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Client with empty data/results folders."""
    monkeypatch.setenv("STELLIX_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STELLIX_RESULTS_DIR", str(tmp_path / "results"))
    return TestClient(create_app())


def test_health(client) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["version"]


def test_overview_without_data_does_not_invent_results(client) -> None:
    body = client.get("/api/overview").json()
    assert body["dataset"] == {"available": False}
    assert body["evaluation"]["available"] is False
    assert "run_evaluation.py" in body["evaluation"]["command"]
    assert body["synthetic"]["width"] == 512


def test_overview_reads_saved_results(client, tmp_path) -> None:
    runs = run_synthetic_experiments(seeds=(1, 2), n_timing_repeats=1)
    folder = tmp_path / "results"
    folder.mkdir()
    runs.to_csv(folder / "runs.csv", index=False)
    summarize_runs(runs).to_csv(folder / "summary.csv", index=False)
    ev = client.get("/api/overview").json()["evaluation"]
    assert ev["available"] and ev["n_runs"] == len(runs) and ev["seeds_per_level"] == 2
    assert [lv["level"] for lv in ev["levels"]] == ["low", "medium", "high"]
    assert 0 <= ev["levels"][0]["methods"]["opencv"]["f1"] <= 1


def test_synthetic_preview_is_black_background_png(client) -> None:
    res = client.get("/api/previews/synthetic")
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    image = Image.open(io.BytesIO(res.content))
    assert image.size == (512, 512) and image.mode == "L"
    assert image.getextrema()[1] == 255 and image.getpixel((0, 0)) < 40


def test_preview_errors(client) -> None:
    assert client.get("/api/previews/real").status_code == 404
    assert client.get("/api/previews/other").status_code == 404
