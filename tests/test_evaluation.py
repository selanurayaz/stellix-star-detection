"""Tests for matching, metrics, experiments and artefact flagging."""

import numpy as np
import pandas as pd
import pytest

from stellix.detection import flag_artifact_candidates
from stellix.evaluation import (
    detection_metrics,
    evaluate_detection,
    match_points,
    photometry_errors,
    position_errors,
    run_single,
    run_synthetic_experiments,
    summarize_runs,
)


def test_match_is_one_to_one() -> None:
    truth = np.array([[10.0, 10.0]])
    det = np.array([[10.5, 10.0], [10.0, 11.0], [10.2, 10.1]])  # three detections, one star
    m = match_points(truth, det, tolerance=2.0)
    assert (m.tp, m.fp, m.fn) == (1, 2, 0)
    assert m.det_idx[0] == 2  # the closest one wins
    two_truth = np.array([[10.0, 10.0], [11.5, 10.0]])
    m = match_points(two_truth, np.array([[10.8, 10.0]]), 2.0)
    assert (m.tp, m.fp, m.fn) == (1, 0, 1)


def test_match_maximises_count_before_distance() -> None:
    # Greedy nearest-first would pair det0 with truth1 (d=0.1) and lose truth0.
    truth = np.array([[0.0, 0.0], [1.9, 0.0]])
    det = np.array([[1.8, 0.0], [3.5, 0.0]])
    m = match_points(truth, det, tolerance=2.0)
    assert m.tp == 2
    assert set(zip(m.truth_idx, m.det_idx, strict=True)) == {(0, 0), (1, 1)}


def test_match_tolerance_is_configurable() -> None:
    truth, det = np.array([[0.0, 0.0]]), np.array([[3.0, 0.0]])
    assert match_points(truth, det).tp == 0  # default 2 px
    assert match_points(truth, det, tolerance=3.5).tp == 1


def test_empty_inputs() -> None:
    xy = np.array([[1.0, 1.0], [5.0, 5.0]])
    none = np.empty((0, 2))
    assert (match_points(xy, none).tp, match_points(xy, none).fn) == (0, 2)
    assert (match_points(none, xy).fp, match_points(none, none).tp) == (2, 0)
    assert detection_metrics(0, 0, 0) == {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    assert position_errors(np.empty(0))["pos_rmse"] != position_errors(np.empty(0))["pos_rmse"]


def test_known_tp_fp_fn_metrics() -> None:
    truth = pd.DataFrame(
        {
            "id": range(5),
            "x": [10, 20, 30, 40, 50.0],
            "y": [10.0] * 5,
            "flux": [100.0, 200.0, 300.0, 400.0, 500.0],
        }
    )
    det = pd.DataFrame(
        {
            "id": range(5),
            "x": [10.5, 20.0, 30.0, 70.0, 80.0],
            "y": [10.0] * 5,
            "flux": [110.0, 180.0, 330.0, 1.0, 1.0],
            "reliable": [True, True, False, True, True],
        }
    )
    res = evaluate_detection(truth, det)
    m = res.metrics
    assert (m["tp"], m["fp"], m["fn"]) == (3, 2, 2)
    assert m["precision"] == pytest.approx(3 / 5)
    assert m["recall"] == pytest.approx(3 / 5)
    assert m["f1"] == pytest.approx(0.6)
    assert m["pos_mean_err"] == pytest.approx(0.5 / 3)
    assert m["pos_rmse"] == pytest.approx(np.sqrt(0.25 / 3))
    assert sorted(res.false_positive_ids) == [3, 4]
    assert sorted(res.false_negative_ids) == [3, 4]
    # Photometry: only stars 0 and 1 are reliable -> errors +10 and -20.
    assert (m["phot_n_used"], m["phot_n_excluded"]) == (2, 1)
    assert m["phot_mae"] == pytest.approx(15.0)
    assert m["phot_rmse"] == pytest.approx(np.sqrt((100 + 400) / 2))
    assert m["flux_rel_err_pct_mean"] == pytest.approx((10.0 - 10.0) / 2)
    assert m["flux_abs_rel_err_pct_mean"] == pytest.approx(10.0)


def test_empty_detections_and_empty_truth() -> None:
    truth = pd.DataFrame({"id": [0, 1], "x": [1.0, 5.0], "y": [1.0, 5.0], "flux": [1.0, 2.0]})
    nodet = pd.DataFrame({"id": [], "x": [], "y": []})
    m = evaluate_detection(truth, nodet).metrics
    assert (m["tp"], m["fp"], m["fn"], m["recall"], m["precision"]) == (0, 0, 2, 0.0, 0.0)
    assert np.isnan(m["phot_mae"]) and m["phot_n_used"] == 0
    notruth = truth.iloc[0:0]
    det = pd.DataFrame({"id": [0], "x": [1.0], "y": [1.0]})
    m = evaluate_detection(notruth, det).metrics
    assert (m["tp"], m["fp"], m["fn"]) == (0, 1, 0)


def test_photometry_error_formulae() -> None:
    out = photometry_errors(np.array([100.0, 200.0]), np.array([110.0, 190.0]))
    assert out["phot_mae"] == pytest.approx(10.0)
    assert out["phot_rmse"] == pytest.approx(10.0)
    assert out["flux_rel_err_pct_mean"] == pytest.approx(2.5)  # (+10% and -5%)/2
    assert out["flux_abs_rel_err_pct_mean"] == pytest.approx(7.5)


def test_repeated_runs_are_identical_and_detectors_share_images() -> None:
    a, b = run_single("medium", 7, n_timing_repeats=1), run_single("medium", 7, n_timing_repeats=1)
    np.testing.assert_array_equal(a.synthetic.image, b.synthetic.image)
    for method in ("opencv", "dao"):
        pd.testing.assert_frame_equal(a.tables[method], b.tables[method])
        assert a.evaluations[method].metrics == b.evaluations[method].metrics
    assert a.timings["preprocess"] > 0


def test_experiment_table_and_summary() -> None:
    runs = run_synthetic_experiments(levels=("low", "high"), seeds=(1, 2, 3), n_timing_repeats=1)
    assert len(runs) == 2 * 3 * 2
    assert {"precision", "recall", "f1", "detect_seconds", "total_seconds"} <= set(runs.columns)
    assert (runs.total_seconds > runs.detect_seconds).all()
    summary = summarize_runs(runs)
    assert len(summary) == 4 and (summary.n_runs == 3).all()
    low_opencv = summary[(summary.level == "low") & (summary.method == "opencv")].iloc[0]
    expected = runs[(runs.level == "low") & (runs.method == "opencv")].f1
    assert low_opencv.f1_mean == pytest.approx(expected.mean())
    assert low_opencv.f1_std == pytest.approx(expected.std())


def test_artifact_flagging() -> None:
    table = pd.DataFrame(
        {
            "x_local": [100.0, 101.0, 100.0, 300.0, 150.0, 400.0],
            "y_local": [100.0, 300.0, 600.0, 100.0, 100.0, 400.0],
            "peak": [1000.0, 10.0, 10.0, 10.0, 500.0, 10.0],
        }
    )
    out = flag_artifact_candidates(table, bright_peak=900.0, spike_length=300.0, halo_radius=50.0)
    # [1] vertical spike, [3] horizontal spike (dx=200); [2] too far (500); [4] bright enough to
    # be kept (peak ratio 0.5); [5] unrelated; the source itself is kept.
    assert out.artifact_suspect.tolist() == [False, True, False, True, False, False]
    assert "artifact_suspect" not in table.columns  # input is not modified
