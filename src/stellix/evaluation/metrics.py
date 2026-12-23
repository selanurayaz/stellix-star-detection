"""Ground-truth matching and performance metrics for star detection.

Conventions: coordinates are in the same pixel frame for truth and detections.
Precision, recall and F1 use ``0.0`` when their denominator is zero (e.g. no
detections at all), so that averages over runs stay defined. Position and
photometry errors are ``NaN`` when no matched pair is available.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

DEFAULT_TOLERANCE = 2.0


@dataclass(frozen=True)
class MatchResult:
    """One-to-one matching of truth stars to detections."""

    truth_idx: np.ndarray
    det_idx: np.ndarray
    distances: np.ndarray
    n_truth: int
    n_det: int

    @property
    def tp(self) -> int:
        """Number of true positives (matched pairs)."""
        return int(len(self.truth_idx))

    @property
    def fp(self) -> int:
        """Number of detections without a truth star."""
        return self.n_det - self.tp

    @property
    def fn(self) -> int:
        """Number of truth stars without a detection."""
        return self.n_truth - self.tp

    @property
    def unmatched_truth(self) -> np.ndarray:
        """Indices of missed truth stars."""
        return np.setdiff1d(np.arange(self.n_truth), self.truth_idx)

    @property
    def unmatched_det(self) -> np.ndarray:
        """Indices of false detections."""
        return np.setdiff1d(np.arange(self.n_det), self.det_idx)


def match_points(
    truth_xy: np.ndarray, det_xy: np.ndarray, tolerance: float = DEFAULT_TOLERANCE
) -> MatchResult:
    """Match detections to truth one-to-one within ``tolerance`` pixels.

    The optimal assignment first maximises the number of valid matches and,
    among those, minimises the total distance (Hungarian algorithm). A truth
    star can never be counted as several true positives, and a detection can
    never match two stars.
    """
    truth_xy = np.asarray(truth_xy, dtype=float).reshape(-1, 2)
    det_xy = np.asarray(det_xy, dtype=float).reshape(-1, 2)
    n, m = len(truth_xy), len(det_xy)
    empty = np.empty(0, dtype=int)
    if n == 0 or m == 0:
        return MatchResult(empty, empty, np.empty(0), n, m)
    dist = cdist(truth_xy, det_xy)
    big = (n + m + 1) * tolerance + 1.0  # larger than any possible sum of valid distances
    rows, cols = linear_sum_assignment(np.where(dist <= tolerance, dist, big))
    ok = dist[rows, cols] <= tolerance
    return MatchResult(rows[ok], cols[ok], dist[rows[ok], cols[ok]], n, m)


def detection_metrics(tp: int, fp: int, fn: int) -> dict[str, float]:
    """Return precision, recall and F1 (0.0 where undefined)."""
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def position_errors(distances: np.ndarray) -> dict[str, float]:
    """Return mean and RMSE of the matched position errors (pixels)."""
    if len(distances) == 0:
        return {"pos_mean_err": np.nan, "pos_rmse": np.nan}
    return {
        "pos_mean_err": float(np.mean(distances)),
        "pos_rmse": float(np.sqrt(np.mean(distances**2))),
    }


def photometry_errors(flux_true: np.ndarray, flux_measured: np.ndarray) -> dict[str, float]:
    """Return MAE, RMSE (flux units) and relative flux errors (%) of measured vs true flux."""
    flux_true = np.asarray(flux_true, dtype=float)
    err = np.asarray(flux_measured, dtype=float) - flux_true
    if err.size == 0:
        keys = ("phot_mae", "phot_rmse", "flux_rel_err_pct_mean", "flux_abs_rel_err_pct_mean")
        return dict.fromkeys(keys, np.nan)
    rel = 100.0 * err / flux_true
    return {
        "phot_mae": float(np.mean(np.abs(err))),
        "phot_rmse": float(np.sqrt(np.mean(err**2))),
        "flux_rel_err_pct_mean": float(np.mean(rel)),
        "flux_abs_rel_err_pct_mean": float(np.mean(np.abs(rel))),
    }


@dataclass(frozen=True)
class EvaluationResult:
    """Metrics of one detector on one image plus the per-star match table."""

    metrics: dict[str, float]
    matches: pd.DataFrame
    false_positive_ids: np.ndarray
    false_negative_ids: np.ndarray


def evaluate_detection(
    truth: pd.DataFrame, detections: pd.DataFrame, tolerance: float = DEFAULT_TOLERANCE
) -> EvaluationResult:
    """Evaluate detections against a synthetic ground truth table.

    ``truth`` needs ``id, x, y, flux``; ``detections`` needs ``id, x, y`` and,
    for photometric metrics, ``flux`` and a boolean ``reliable`` column.
    Photometric errors use only matched stars with a reliable measurement; the
    others are counted in ``phot_n_excluded``.
    """
    match = match_points(truth[["x", "y"]].to_numpy(), detections[["x", "y"]].to_numpy(), tolerance)
    t_rows = truth.iloc[match.truth_idx]
    d_rows = detections.iloc[match.det_idx]
    matches = pd.DataFrame(
        {
            "truth_id": t_rows["id"].to_numpy(),
            "det_id": d_rows["id"].to_numpy(),
            "distance": match.distances,
            "flux_true": t_rows["flux"].to_numpy(),
        }
    )
    if "flux" in detections:
        matches["flux_measured"] = d_rows["flux"].to_numpy()
        reliable = d_rows["reliable"].to_numpy(dtype=bool) if "reliable" in detections else True
        matches["usable"] = reliable & np.isfinite(matches["flux_measured"])
    else:
        matches["flux_measured"] = np.nan
        matches["usable"] = False
    used = matches[matches["usable"]]

    metrics: dict[str, float] = {
        "n_truth": match.n_truth,
        "n_detected": match.n_det,
        "tp": match.tp,
        "fp": match.fp,
        "fn": match.fn,
        **detection_metrics(match.tp, match.fp, match.fn),
        **position_errors(match.distances),
        "phot_n_used": len(used),
        "phot_n_excluded": match.tp - len(used),
        **photometry_errors(used["flux_true"].to_numpy(), used["flux_measured"].to_numpy()),
    }
    return EvaluationResult(
        metrics,
        matches,
        detections.iloc[match.unmatched_det]["id"].to_numpy(),
        truth.iloc[match.unmatched_truth]["id"].to_numpy(),
    )
