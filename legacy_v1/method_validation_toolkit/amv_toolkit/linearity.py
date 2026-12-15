"""Linearity, calibration curve, and regression diagnostics (ICH Q2(R1))."""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats


def fit_linear_calibration(conc: np.ndarray, response: np.ndarray) -> dict:
    """Ordinary least-squares linear regression: response = slope * conc + intercept."""
    conc = np.asarray(conc, dtype=float)
    response = np.asarray(response, dtype=float)
    slope, intercept, r_value, p_value, std_err = stats.linregress(conc, response)
    y_pred = slope * conc + intercept
    residuals = response - y_pred
    n = len(conc)
    # Standard error of the regression (residual standard deviation)
    s_yx = np.sqrt(np.sum(residuals**2) / (n - 2)) if n > 2 else np.nan
    return {
        "slope": slope,
        "intercept": intercept,
        "r": r_value,
        "r2": r_value**2,
        "p_value": p_value,
        "std_err_slope": std_err,
        "s_yx": s_yx,
        "n": n,
        "y_pred": y_pred,
        "residuals": residuals,
    }


def linearity_summary(cal_df: pd.DataFrame, conc_col: str = "Concentration",
                      resp_col: str = "Response") -> dict:
    """Return a dictionary of linearity parameters suitable for reporting."""
    fit = fit_linear_calibration(cal_df[conc_col].values, cal_df[resp_col].values)
    # Back-calculated concentrations (useful for % bias at each level)
    conc = cal_df[conc_col].values.astype(float)
    resp = cal_df[resp_col].values.astype(float)
    back_calc = (resp - fit["intercept"]) / fit["slope"]
    pct_bias = (back_calc - conc) / conc * 100.0

    summary = {
        "slope": fit["slope"],
        "intercept": fit["intercept"],
        "r": fit["r"],
        "r2": fit["r2"],
        "s_yx": fit["s_yx"],
        "n_points": fit["n"],
        "calibration_levels": cal_df.copy(),
        "back_calculated": back_calc,
        "pct_bias": pct_bias,
        "residuals": fit["residuals"], 
    }
    return summary