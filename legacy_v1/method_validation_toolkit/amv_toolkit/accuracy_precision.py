"""Accuracy (% recovery) and precision (%RSD, repeatability/intermediate)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats


def accuracy_by_level(acc_df: pd.DataFrame,
                      nominal_col: str = "Nominal",
                      measured_col: str = "Measured") -> pd.DataFrame:
    """
    Expected columns: Level, Nominal, Measured (replicates).
    Returns per-level mean recovery and %RSD.
    """
    grouped = acc_df.groupby("Level")
    rows = []
    for level, g in grouped:
        nominal = g[nominal_col].iloc[0]
        measured = g[measured_col].values.astype(float)
        mean_m = np.mean(measured)
        sd_m = np.std(measured, ddof=1) if len(measured) > 1 else np.nan
        recovery = mean_m / nominal * 100.0 if nominal != 0 else np.nan
        rsd = sd_m / mean_m * 100.0 if mean_m != 0 else np.nan
        rows.append({
            "Level": level,
            "Nominal": nominal,
            "n": len(measured),
            "Mean_Measured": mean_m,
            "SD": sd_m,
            "Recovery_%": recovery,
            "RSD_%": rsd,
        })
    return pd.DataFrame(rows)


def precision_summary(rep_df: pd.DataFrame,
                      value_col: str = "Measured",
                      group_cols: list[str] | None = None) -> dict:
    """
    Compute repeatability (within-run) and intermediate precision.
    If group_cols is None, all replicates are treated as one group.
    """
    if group_cols is None:
        group_cols = []
    values = rep_df[value_col].values.astype(float)
    overall_mean = np.mean(values)
    overall_sd = np.std(values, ddof=1) if len(values) > 1 else np.nan
    overall_rsd = overall_sd / overall_mean * 100.0 if overall_mean != 0 else np.nan

    # If run/day columns exist, compute intermediate precision via one-way ANOVA
    intermediate_sd = np.nan
    if group_cols:
        groups = [g[value_col].values.astype(float) for _, g in rep_df.groupby(group_cols)]
        if len(groups) > 1 and all(len(g) > 1 for g in groups):
            # Pooled within-group SD = repeatability
            within_var = np.mean([np.var(g, ddof=1) for g in groups])
            repeatability_sd = np.sqrt(within_var)
            # Between-group variance component
            grand_mean = np.mean(values)
            between_var = np.var([np.mean(g) for g in groups], ddof=1)
            n_per_group = np.mean([len(g) for g in groups])
            if n_per_group > 0:
                sigma_between = max(0.0, between_var - within_var / n_per_group)
            else:
                sigma_between = 0.0
            intermediate_sd = np.sqrt(within_var + sigma_between)
        else:
            repeatability_sd = overall_sd
    else:
        repeatability_sd = overall_sd

    return {
        "overall_mean": overall_mean,
        "overall_sd": overall_sd,
        "overall_rsd": overall_rsd,
        "repeatability_sd": repeatability_sd,
        "repeatability_rsd": repeatability_sd / overall_mean * 100.0 if overall_mean != 0 else np.nan,
        "intermediate_sd": intermediate_sd,
        "intermediate_rsd": intermediate_sd / overall_mean * 100.0 if overall_mean != 0 else np.nan,
    }


def confidence_interval(mean: float, sd: float, n: int, level: float = 0.95) -> tuple[float, float]:
    """Two-sided t-based confidence interval for the mean."""
    if n < 2 or np.isnan(sd):
        return (np.nan, np.nan)
    alpha = 1 - level
    t_crit = stats.t.ppf(1 - alpha / 2, df=n - 1)
    margin = t_crit * sd / np.sqrt(n)
    return (mean - margin, mean + margin)