"""Common result format shared by all star detectors.

Coordinates: ``x``/``y`` are 0-based pixel-centre coordinates in the FULL image
frame (``x`` = column, ``y`` = row). When a detector runs on a cut-out, pass
``origin=(row0, col0)`` of the cut-out so ``x``/``y`` are shifted into the full
frame, while ``x_local``/``y_local`` stay relative to the processed array.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

COLUMNS: tuple[str, ...] = (
    "id",
    "method",
    "x",
    "y",
    "x_local",
    "y_local",
    "peak",
    "area",
    "circularity",
    "sharpness",
    "roundness",
)


@dataclass(frozen=True)
class DetectionResult:
    """Detected star candidates, the method's runtime and the parameters used."""

    table: pd.DataFrame
    method: str
    seconds: float
    params: dict = field(default_factory=dict)

    def __len__(self) -> int:
        """Return the number of candidates."""
        return len(self.table)


def make_table(
    method: str,
    x_local: np.ndarray,
    y_local: np.ndarray,
    peak: np.ndarray,
    origin: tuple[int, int] = (0, 0),
    area: np.ndarray | None = None,
    circularity: np.ndarray | None = None,
    sharpness: np.ndarray | None = None,
    roundness: np.ndarray | None = None,
) -> pd.DataFrame:
    """Build the common table, sorted by decreasing peak, with fresh ids."""
    n = len(x_local)
    nan = np.full(n, np.nan)
    table = pd.DataFrame(
        {
            "method": method,
            "x": np.asarray(x_local, dtype=float) + origin[1],
            "y": np.asarray(y_local, dtype=float) + origin[0],
            "x_local": np.asarray(x_local, dtype=float),
            "y_local": np.asarray(y_local, dtype=float),
            "peak": np.asarray(peak, dtype=float),
            "area": nan if area is None else np.asarray(area, dtype=float),
            "circularity": nan if circularity is None else np.asarray(circularity, dtype=float),
            "sharpness": nan if sharpness is None else np.asarray(sharpness, dtype=float),
            "roundness": nan if roundness is None else np.asarray(roundness, dtype=float),
        }
    )
    table = table.sort_values("peak", ascending=False, ignore_index=True)
    table.insert(0, "id", np.arange(len(table)))
    return table[list(COLUMNS)]
