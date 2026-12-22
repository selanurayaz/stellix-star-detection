"""Evaluation of detection and photometry against synthetic ground truth."""

from stellix.evaluation.experiments import (
    METHODS,
    SingleRun,
    run_single,
    run_synthetic_experiments,
    summarize_runs,
)
from stellix.evaluation.metrics import (
    DEFAULT_TOLERANCE,
    EvaluationResult,
    MatchResult,
    detection_metrics,
    evaluate_detection,
    match_points,
    photometry_errors,
    position_errors,
)

__all__ = [
    "DEFAULT_TOLERANCE",
    "METHODS",
    "EvaluationResult",
    "MatchResult",
    "SingleRun",
    "detection_metrics",
    "evaluate_detection",
    "match_points",
    "photometry_errors",
    "position_errors",
    "run_single",
    "run_synthetic_experiments",
    "summarize_runs",
]
