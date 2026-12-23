"""Basic Streamlit AppTest checks (no large FITS file needed)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from stellix.evaluation import run_synthetic_experiments, summarize_runs

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGES = [
    "Genel Bakış",
    "Görüntü Analizi",
    "Fotometrik Analiz",
    "Sentetik Laboratuvar",
    "Algoritma Karşılaştırması",
    "Proje Hakkında",
]


@pytest.fixture
def empty_env(tmp_path, monkeypatch):
    """Point the app at empty data/results folders."""
    monkeypatch.setenv("STELLIX_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STELLIX_RESULTS_DIR", str(tmp_path / "results"))
    return tmp_path


def open_page(page: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.sidebar.radio(key="page").set_value(page).run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_without_data(empty_env, page: str) -> None:
    at = open_page(page)
    assert not at.exception, [e.value for e in at.exception]


def test_comparison_shows_instructions_when_results_missing(empty_env) -> None:
    at = open_page("Algoritma Karşılaştırması")
    assert any("Deney sonuçları bulunamadı" in w.value for w in at.warning)
    assert any("run_evaluation.py" in c.value for c in at.code)


def test_comparison_renders_saved_results(empty_env) -> None:
    runs = run_synthetic_experiments(seeds=(1, 2), n_timing_repeats=1)
    folder = empty_env / "results"
    folder.mkdir()
    runs.to_csv(folder / "runs.csv", index=False)
    summarize_runs(runs).to_csv(folder / "summary.csv", index=False)
    at = open_page("Algoritma Karşılaştırması")
    assert not at.exception
    assert not any("bulunamadı" in w.value for w in at.warning)


def test_analysis_synthetic_demo_flow_and_photometry(empty_env) -> None:
    at = open_page("Görüntü Analizi")
    at.radio(key="analysis_source").set_value("Sentetik demo").run()
    assert not at.exception
    at.button[0].click().run()  # "Analizi başlat"
    assert not at.exception, [e.value for e in at.exception]
    assert "analysis" in at.session_state
    result = at.session_state["analysis"]
    assert set(result.tables) == {"opencv", "dao"} and len(result.tables["opencv"]) > 50
    at.sidebar.radio(key="page").set_value("Fotometrik Analiz").run()
    assert not at.exception
    assert any(m.label == "Güvenilir ölçüm" for m in at.metric)


def test_analysis_rejects_empty_method_selection(empty_env) -> None:
    at = open_page("Görüntü Analizi")
    at.radio(key="analysis_source").set_value("Sentetik demo").run()
    at.multiselect[0].set_value([])
    at.button[0].click().run()
    assert any("En az bir algoritma" in e.value for e in at.error)
    assert "analysis" not in at.session_state


def test_lab_runs_and_reports_metrics(empty_env) -> None:
    at = open_page("Sentetik Laboratuvar")
    at.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    run = at.session_state["lab"]
    for ev in run.evaluations.values():
        m = ev.metrics
        assert m["tp"] + m["fn"] == m["n_truth"]
        assert 0.0 <= m["f1"] <= 1.0
