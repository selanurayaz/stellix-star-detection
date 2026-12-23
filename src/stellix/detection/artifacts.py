"""Optional flagging of candidates that likely belong to a bright star's artefacts.

Very bright (often saturated) stars produce bleed columns, diffraction spikes
and extended halos in which detectors report many spurious candidates. This
heuristic flags candidates that lie on the spike lines (image axes through the
bright source) or inside the halo disc of a much brighter candidate.

RISK: real stars lying on those lines or inside the halo are flagged too (the
heuristic cannot tell them apart), and spikes of a rotated image are not along
the axes. Without a reference catalogue the effect on accuracy cannot be
measured; treat flagged rows as "suspect", not as proven false detections.
"""

import numpy as np
import pandas as pd


def flag_artifact_candidates(
    table: pd.DataFrame,
    bright_peak: float,
    spike_halfwidth: float = 3.0,
    spike_length: float = 300.0,
    halo_radius: float = 60.0,
    max_peak_ratio: float = 0.1,
) -> pd.DataFrame:
    """Return a copy of ``table`` with a boolean ``artifact_suspect`` column.

    Args:
        table: Detections with ``x_local``, ``y_local`` and ``peak``.
        bright_peak: Candidates with ``peak >= bright_peak`` act as artefact sources.
        spike_halfwidth: Half width (pixels) of the vertical/horizontal spike band.
        spike_length: Reach (pixels) of the spike bands from the source.
        halo_radius: Radius (pixels) of the halo disc around the source.
        max_peak_ratio: A candidate is flagged only if its peak is below this
            fraction of the bright source's peak (comparably bright stars are kept).

    """
    out = table.copy()
    suspect = np.zeros(len(out), dtype=bool)
    x, y, peak = (out[c].to_numpy(dtype=float) for c in ("x_local", "y_local", "peak"))
    for i in np.nonzero(peak >= bright_peak)[0]:
        dx, dy = np.abs(x - x[i]), np.abs(y - y[i])
        on_spike = ((dx <= spike_halfwidth) & (dy <= spike_length)) | (
            (dy <= spike_halfwidth) & (dx <= spike_length)
        )
        in_halo = np.hypot(dx, dy) <= halo_radius
        suspect |= (on_spike | in_halo) & (peak < max_peak_ratio * peak[i])
    out["artifact_suspect"] = suspect
    return out
