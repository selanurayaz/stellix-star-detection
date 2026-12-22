"""Star detection algorithms."""

from stellix.detection.artifacts import flag_artifact_candidates
from stellix.detection.common import COLUMNS, DetectionResult
from stellix.detection.dao_detector import detect_stars_dao
from stellix.detection.opencv_detector import OpenCVParams, detect_stars_opencv

__all__ = [
    "COLUMNS",
    "DetectionResult",
    "OpenCVParams",
    "detect_stars_dao",
    "detect_stars_opencv",
    "flag_artifact_candidates",
]
