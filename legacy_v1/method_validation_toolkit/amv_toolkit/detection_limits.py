"""LOD and LOQ estimation from calibration curve (ICH Q2(R1) 3.3σ/S, 10σ/S)."""
from __future__ import annotations
import numpy as np


def lod_loq_from_calibration(slope: float, s_yx: float) -> dict:
    """
    σ is estimated as the residual standard deviation (s_yx) of the calibration curve.
    LOD = 3.3 * σ / S
    LOQ = 10 * σ / S
    """
    if slope == 0 or np.isnan(s_yx):
        return {"LOD": np.nan, "LOQ": np.nan, "sigma": s_yx, "slope": slope}
    lod = 3.3 * s_yx / abs(slope)
    loq = 10.0 * s_yx / abs(slope)
    return {"LOD": lod, "LOQ": loq, "sigma": s_yx, "slope": slope}


def lod_loq_from_blank(blank_responses: np.ndarray) -> dict:
    """Alternative: mean blank + 3*SD (LOD) and +10*SD (LOQ)."""
    blank = np.asarray(blank_responses, dtype=float)
    mean_b = np.mean(blank)
    sd_b = np.std(blank, ddof=1) if len(blank) > 1 else np.nan
    return {
        "blank_mean": mean_b,
        "blank_sd": sd_b,
        "LOD_response": mean_b + 3 * sd_b,
        "LOQ_response": mean_b + 10 * sd_b,
    }