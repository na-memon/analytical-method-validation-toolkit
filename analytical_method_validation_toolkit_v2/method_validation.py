"""Analytical Method Validation Toolkit (Version 2).

Takes HPLC-style validation data (CSV files) and produces:

* system suitability (with gating)
* linearity (OLS + weighted regression model selection, r, R-squared, sigma, LOD/LOQ)
* accuracy (% recovery at three levels)
* precision (repeatability and intermediate precision)
* specificity (blank/placebo interference, peak purity, resolution, mass balance)
* robustness (parameter perturbations and assay sensitivity)
* solution stability (recovery over time, trend slope %/h)
* a pass / fail evaluation against YOUR acceptance criteria
* a formatted PDF report with charts and SHA-256 data provenance

Developed by Dr. Najeeb Akhter.
IMPORTANT: acceptance criteria are set by your SOP, protocol or the applicable guideline.
The values in data/criteria.csv are typical examples, not a regulatory statement.

Usage:
    python method_validation.py --data data --criteria data/criteria.csv --out output
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

SOFTWARE_VERSION = "2.0.0"
AUTHOR = "Dr. Najeeb Akhter"

GREEN, DARK, YEL, RED, MUTE, GRID = "#1DBF73", "#0E3B2E", "#FFD54A", "#E5484D", "#6B7280", "#E5E7EB"
NOMINAL = 100.0   # test concentration in ug/mL (the 100 % level)

# ------------------------------------------------------------------ JSON serialization
def _json_default(obj):
    """JSON serializer for NumPy types and 1D/ND arrays."""
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.floating):
        return None if (np.isnan(obj) or np.isinf(obj)) else float(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return str(obj)

# ------------------------------------------------------------------ provenance
def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ loading
def load_criteria(path: str | Path) -> dict[str, float]:
    """Read the acceptance criteria (key, value) from a CSV file."""
    df = pd.read_csv(path)
    return {r.key: float(r.value) for r in df.itertuples()}


def load_data(folder: str | Path) -> dict[str, pd.DataFrame]:
    folder = Path(folder)
    data = {name: pd.read_csv(folder / f"{name}.csv")
            for name in ("linearity", "accuracy", "precision", "system_suitability")}
    # Optional v2 study files (loaded when present)
    optional = {
        "specificity": "specificity.csv",
        "robustness": "robustness.csv",
        "solution_stability": "solution_stability.csv",
    }
    for key, fname in optional.items():
        p = folder / fname
        if p.exists():
            data[key] = pd.read_csv(p)
    return data


# ------------------------------------------------------------------ calculations
def linearity(df: pd.DataFrame) -> dict:
    """Least-squares calibration line: area = slope * concentration + intercept."""
    x = df["conc_ug_ml"].to_numpy(float)
    y = df["peak_area"].to_numpy(float)
    n = len(x)
    fit = stats.linregress(x, y)
    pred = fit.intercept + fit.slope * x
    resid = y - pred
    syx = float(np.sqrt((resid ** 2).sum() / (n - 2)))
    tcrit = stats.t.ppf(0.975, n - 2)
    response_100 = fit.intercept + fit.slope * NOMINAL
    back_calc = (y - fit.intercept) / fit.slope
    pct_bias = (back_calc - x) / x * 100.0
    return {
        "n": n,
        "levels": sorted(df["level_pct"].unique().tolist()),
        "slope": float(fit.slope), "intercept": float(fit.intercept),
        "r": float(fit.rvalue), "r2": float(fit.rvalue ** 2),
        "syx": syx,
        "slope_ci": (float(fit.slope - tcrit * fit.stderr), float(fit.slope + tcrit * fit.stderr)),
        "intercept_pct": float(fit.intercept / response_100 * 100),
        "lod": float(3.3 * syx / fit.slope),
        "loq": float(10.0 * syx / fit.slope),
        "range": (float(x.min()), float(x.max())),
        "back_calc": back_calc,
        "pct_bias": pct_bias,
        "x": x, "y": y, "resid": resid,
    }


def weighted_linearity(df: pd.DataFrame, weighting: str = "1/x2") -> dict:
    """Weighted least-squares (WLS) regression for heteroscedastic HPLC data."""
    x = df["conc_ug_ml"].to_numpy(float)
    y = df["peak_area"].to_numpy(float)
    eps = np.finfo(float).eps
    x_safe = np.where(x == 0, eps, x)
    y_safe = np.where(y == 0, eps, y)

    if weighting == "1":
        w = np.ones_like(x)
    elif weighting == "1/x":
        w = 1.0 / x_safe
    elif weighting == "1/x2":
        w = 1.0 / (x_safe ** 2)
    elif weighting == "1/y":
        w = 1.0 / y_safe
    elif weighting == "1/y2":
        w = 1.0 / (y_safe ** 2)
    else:
        raise ValueError(f"Unsupported weighting: {weighting}")

    w = w / np.mean(w)
    X = np.column_stack([x, np.ones_like(x)])
    W = np.diag(w)
    beta = np.linalg.solve(X.T @ W @ X, X.T @ W @ y)
    slope, intercept = float(beta[0]), float(beta[1])

    pred = slope * x + intercept
    resid = y - pred
    back_calc = (y - intercept) / slope
    pct_bias = (back_calc - x) / x * 100.0

    y_bar_w = np.sum(w * y) / np.sum(w)
    ss_res_w = np.sum(w * resid ** 2)
    ss_tot_w = np.sum(w * (y - y_bar_w) ** 2)
    r2_w = float(1.0 - ss_res_w / ss_tot_w) if ss_tot_w > 0 else np.nan
    n = len(x)
    syx_w = float(np.sqrt(ss_res_w / (n - 2))) if n > 2 else np.nan

    lowest_mask = x == x.min()
    llq_bias = float(np.max(np.abs(pct_bias[lowest_mask]))) if lowest_mask.any() else np.nan
    return {
        "weighting": weighting,
        "slope": slope,
        "intercept": intercept,
        "r2_weighted": r2_w,
        "syx_weighted": syx_w,
        "back_calc": back_calc,
        "pct_bias": pct_bias,
        "max_abs_bias_pct": float(np.max(np.abs(pct_bias))),
        "llq_bias_pct": llq_bias,
        "sum_abs_rel_error": float(np.sum(np.abs(pct_bias))),
        "x": x, "y": y, "resid": resid,
    }


def select_weighting(df: pd.DataFrame,
                     candidates: tuple[str, ...] = ("1", "1/x", "1/x2", "1/y", "1/y2")) -> tuple[dict, list[dict]]:
    """Compare candidate weightings and choose the one minimizing max bias."""
    models = [weighted_linearity(df, w) for w in candidates]
    best = min(models, key=lambda m: (m["max_abs_bias_pct"], m["sum_abs_rel_error"]))
    comparison = [
        {
            "weighting": m["weighting"],
            "slope": m["slope"],
            "intercept": m["intercept"],
            "r2_weighted": m["r2_weighted"],
            "max_abs_bias_pct": m["max_abs_bias_pct"],
            "llq_bias_pct": m["llq_bias_pct"],
            "sum_abs_rel_error": m["sum_abs_rel_error"],
        }
        for m in models
    ]
    return best, comparison


def found_conc(area, slope, intercept):
    """Concentration read from the calibration line."""
    return (np.asarray(area, float) - intercept) / slope


def accuracy(df: pd.DataFrame, slope: float, intercept: float) -> dict:
    d = df.copy()
    d["found"] = found_conc(d["peak_area"], slope, intercept)
    d["recovery"] = d["found"] / d["added_ug_ml"] * 100
    per_level = []
    for lvl, g in d.groupby("level_pct"):
        per_level.append({"level_pct": int(lvl), "n": len(g),
                          "mean": float(g["recovery"].mean()),
                          "sd": float(g["recovery"].std(ddof=1)),
                          "rsd": float(g["recovery"].std(ddof=1) / g["recovery"].mean() * 100)})
    allr = d["recovery"]
    tcrit = stats.t.ppf(0.975, len(allr) - 1)
    half = tcrit * allr.std(ddof=1) / np.sqrt(len(allr))
    return {"rows": d, "per_level": per_level, "overall_mean": float(allr.mean()),
            "overall_sd": float(allr.std(ddof=1)),
            "overall_rsd": float(allr.std(ddof=1) / allr.mean() * 100),
            "ci": (float(allr.mean() - half), float(allr.mean() + half)), "n": len(allr)}


def precision(df: pd.DataFrame, slope: float, intercept: float) -> dict:
    d = df.copy()
    d["found"] = found_conc(d["peak_area"], slope, intercept)
    d["assay_pct"] = d["found"] / NOMINAL * 100
    rep = d[d["study"] == "Repeatability"]["assay_pct"]
    inter = d[d["study"] == "Intermediate"]["assay_pct"]
    allv = d["assay_pct"]

    def summ(s):
        return {"n": len(s), "mean": float(s.mean()), "sd": float(s.std(ddof=1)),
                "rsd": float(s.std(ddof=1) / s.mean() * 100)}

    f = rep.var(ddof=1) / inter.var(ddof=1)
    cdf = stats.f.cdf(f, len(rep) - 1, len(inter) - 1)
    p_f = float(2 * min(cdf, 1 - cdf))
    p_t = float(stats.ttest_ind(rep, inter, equal_var=True).pvalue)
    return {"rows": d, "repeatability": summ(rep), "intermediate": summ(inter),
            "combined": summ(allv), "mean_difference": float(abs(rep.mean() - inter.mean())),
            "p_f": p_f, "p_t": p_t}


def system_suitability(df: pd.DataFrame) -> dict:
    def rsd(s):
        return float(s.std(ddof=1) / s.mean() * 100)
    return {"n": len(df), "area_rsd": rsd(df["peak_area"]),
            "rt_rsd": rsd(df["retention_time_min"]),
            "rt_mean": float(df["retention_time_min"].mean()),
            "tailing_max": float(df["tailing_factor"].max()),
            "plates_min": float(df["theoretical_plates"].min()),
            "resolution_min": float(df["resolution"].min()),
            "rows": df}


def specificity(df: pd.DataFrame) -> dict:
    """Evaluate blank/placebo interference, resolution, peak purity, and mass balance."""
    ref = df[df["sample_type"].str.lower() == "reference"]
    if ref.empty:
        ref_area = float(df["analyte_peak_area"].max())
    else:
        ref_area = float(ref["analyte_peak_area"].mean())

    blanks = df[df["sample_type"].str.lower().isin(["blank", "placebo"])].copy()
    if blanks.empty:
        max_interference_pct = 0.0
    else:
        blanks["interference_pct"] = blanks["interfering_peak_area"] / ref_area * 100.0
        max_interference_pct = float(blanks["interference_pct"].max())

    stressed = df[df["sample_type"].str.lower().str.startswith("stressed")]
    if stressed.empty:
        mass_min = mass_max = 100.0
    else:
        mass_min = float(stressed["mass_balance_pct"].min())
        mass_max = float(stressed["mass_balance_pct"].max())

    min_res = float(df["resolution"].min())
    purity_all = bool(df["peak_purity_pass"].astype(bool).all())
    return {
        "rows": df,
        "reference_area": ref_area,
        "max_interference_pct": max_interference_pct,
        "min_resolution": min_res,
        "peak_purity_all": purity_all,
        "mass_balance_min": mass_min,
        "mass_balance_max": mass_max,
    }


def robustness(df: pd.DataFrame) -> dict:
    """Summarize worst-case assay change and chromatographic suitability across perturbations."""
    nominal_row = df[df["level"].str.lower() == "nominal"]
    nominal_assay = float(nominal_row["assay_pct"].mean()) if not nominal_row.empty else 100.0
    d = df.copy()
    d["delta_assay_pct"] = (d["assay_pct"] - nominal_assay).abs()
    per_param = []
    for param, g in d.groupby("parameter"):
        worst = g.loc[g["delta_assay_pct"].idxmax()]
        per_param.append({
            "parameter": param,
            "nominal_assay": nominal_assay,
            "max_delta_assay_pct": float(g["delta_assay_pct"].max()),
            "min_resolution": float(g["resolution"].min()),
            "max_tailing": float(g["tailing_factor"].max()),
            "min_plates": float(g["theoretical_plates"].min()),
            "max_area_rsd_pct": float(g["area_rsd_pct"].max()),
            "worst_level": str(worst["level"]),
            "worst_setting": str(worst["setting"]),
        })
    return {
        "rows": d,
        "nominal_assay": nominal_assay,
        "per_parameter": per_param,
        "max_delta_assay_pct": float(d["delta_assay_pct"].max()),
        "worst_resolution_min": float(d["resolution"].min()),
        "worst_tailing_max": float(d["tailing_factor"].max()),
        "worst_plates_min": float(d["theoretical_plates"].min()),
        "worst_area_rsd_pct": float(d["area_rsd_pct"].max()),
    }


def solution_stability(df: pd.DataFrame) -> dict:
    """Evaluate recovery vs initial across time and estimate linear trend (%/h)."""
    per_condition = []
    d = df.copy()
    for cond, g in d.groupby("condition"):
        t = g["time_h"].to_numpy(float)
        pct = g["measured_pct_initial"].to_numpy(float)
        if len(t) >= 2:
            fit = stats.linregress(t, pct)
            slope, intercept = float(fit.slope), float(fit.intercept)
            r = float(fit.rvalue)
        else:
            slope, intercept, r = 0.0, float(pct[0]), np.nan
        per_condition.append({
            "condition": cond,
            "n": len(g),
            "max_time_h": float(t.max()),
            "min_recovery_pct": float(pct.min()),
            "max_recovery_pct": float(pct.max()),
            "trend_pct_per_h": slope,
            "trend_intercept": intercept,
            "trend_r": r,
            "abs_trend_pct_per_h": abs(slope),
        })
    return {
        "rows": d,
        "per_condition": per_condition,
        "min_recovery_pct": float(d["measured_pct_initial"].min()),
        "max_recovery_pct": float(d["measured_pct_initial"].max()),
        "max_abs_trend_pct_per_h": float(max(c["abs_trend_pct_per_h"] for c in per_condition)),
    }


# ------------------------------------------------------------------ evaluation
def evaluate(res: dict, c: dict) -> list[dict]:
    """Compare results with the acceptance criteria. Returns rows for the summary table."""
    rows: list[dict] = []

    def add(group, parameter, result, criterion, ok):
        rows.append({"group": group, "parameter": parameter, "result": result,
                     "criterion": criterion,
                     "status": "REPORTED" if ok is None else ("PASS" if ok else "FAIL")})

    def crit_val(key, default):
        return float(c.get(key, default))

    # ---- System suitability
    ss = res["ss"]
    ss_checks = [
        (f"Peak area %RSD (n={ss['n']})", f"{ss['area_rsd']:.2f} %",
         f"<= {crit_val('ss_area_rsd_max', 2.0):.1f} %",
         ss["area_rsd"] <= crit_val("ss_area_rsd_max", 2.0)),
        ("Retention time %RSD", f"{ss['rt_rsd']:.2f} %",
         f"<= {crit_val('ss_rt_rsd_max', 1.0):.1f} %",
         ss["rt_rsd"] <= crit_val("ss_rt_rsd_max", 1.0)),
        ("Tailing factor (maximum)", f"{ss['tailing_max']:.2f}",
         f"<= {crit_val('ss_tailing_max', 2.0):.1f}",
         ss["tailing_max"] <= crit_val("ss_tailing_max", 2.0)),
        ("Theoretical plates (minimum)", f"{ss['plates_min']:.0f}",
         f">= {crit_val('ss_plates_min', 2000):.0f}",
         ss["plates_min"] >= crit_val("ss_plates_min", 2000)),
        ("Resolution (minimum)", f"{ss['resolution_min']:.2f}",
         f">= {crit_val('ss_resolution_min', 2.0):.1f}",
         ss["resolution_min"] >= crit_val("ss_resolution_min", 2.0)),
    ]
    for param, val, crit_s, ok in ss_checks:
        add("System suitability", param, val, crit_s, ok)
    ss_gate = all(ok for *_, ok in ss_checks)
    add("System suitability", "System suitability gate", "VALID" if ss_gate else "INVALID",
        "All system suitability criteria met", ss_gate)

    # ---- Linearity & weighted regression
    li = res["lin"]
    add("Linearity", "Correlation coefficient r", f"{li['r']:.5f}",
        f">= {crit_val('linearity_r_min', 0.999):.3f}",
        li["r"] >= crit_val("linearity_r_min", 0.999))
    add("Linearity", "Y-intercept as % of 100 % response",
        f"{abs(li['intercept_pct']):.2f} %",
        f"<= {crit_val('intercept_pct_max', 2.0):.1f} %",
        abs(li["intercept_pct"]) <= crit_val("intercept_pct_max", 2.0))
    add("Range", "Concentrations tested",
        f"{li['range'][0]:.0f} to {li['range'][1]:.0f} ug/mL", "Reported", None)
    add("Sensitivity", "LOD (3.3 x sigma / S)", f"{li['lod']:.2f} ug/mL", "Reported", None)
    add("Sensitivity", "LOQ (10 x sigma / S)", f"{li['loq']:.2f} ug/mL", "Reported", None)

    if "wls" in res and res["wls"]:
        wls = res["wls"]["best"]
        add("Weighted regression", "Selected weighting model", wls["weighting"],
            "Minimizes back-calculated bias", None)
        add("Weighted regression", "Max standard back-calculated bias (%)",
            f"{wls['max_abs_bias_pct']:.2f} %",
            f"<= {crit_val('cal_bias_max_pct', 15.0):.1f} %",
            wls["max_abs_bias_pct"] <= crit_val("cal_bias_max_pct", 15.0))
        add("Weighted regression", "Lowest level (LLOQ) bias (%)",
            f"{wls['llq_bias_pct']:.2f} %",
            f"<= {crit_val('llq_bias_max_pct', 20.0):.1f} %",
            wls["llq_bias_pct"] <= crit_val("llq_bias_max_pct", 20.0))

    # ---- Accuracy
    for lv in res["acc"]["per_level"]:
        add("Accuracy", f"Mean recovery at {lv['level_pct']} % (n={lv['n']})",
            f"{lv['mean']:.1f} %",
            f"{crit_val('recovery_min', 98.0):.1f} to {crit_val('recovery_max', 102.0):.1f} %",
            crit_val("recovery_min", 98.0) <= lv["mean"] <= crit_val("recovery_max", 102.0))

    # ---- Precision
    pr = res["prec"]
    add("Precision", f"Repeatability %RSD (n={pr['repeatability']['n']})",
        f"{pr['repeatability']['rsd']:.2f} %",
        f"<= {crit_val('repeatability_rsd_max', 2.0):.1f} %",
        pr["repeatability"]["rsd"] <= crit_val("repeatability_rsd_max", 2.0))
    add("Precision", f"Intermediate precision %RSD (n={pr['combined']['n']})",
        f"{pr['combined']['rsd']:.2f} %",
        f"<= {crit_val('intermediate_rsd_max', 2.0):.1f} %",
        pr["combined"]["rsd"] <= crit_val("intermediate_rsd_max", 2.0))
    add("Precision", "Difference between the two means",
        f"{pr['mean_difference']:.2f} %",
        f"<= {crit_val('mean_difference_max', 2.0):.1f} %",
        pr["mean_difference"] <= crit_val("mean_difference_max", 2.0))

    # ---- Specificity
    if res.get("spec"):
        sp = res["spec"]
        add("Specificity", "Blank/placebo interference",
            f"{sp['max_interference_pct']:.2f} %",
            f"<= {crit_val('spec_interference_max', 0.5):.1f} %",
            sp["max_interference_pct"] <= crit_val("spec_interference_max", 0.5))
        add("Specificity", "Minimum chromatographic resolution",
            f"{sp['min_resolution']:.2f}",
            f">= {crit_val('spec_resolution_min', 1.5):.1f}",
            sp["min_resolution"] >= crit_val("spec_resolution_min", 1.5))
        add("Specificity", "Peak purity (all critical samples)",
            "PASS" if sp["peak_purity_all"] else "FAIL", "True", sp["peak_purity_all"])
        mb_ok = (crit_val("spec_mass_balance_min", 90.0) <= sp["mass_balance_min"] and
                 sp["mass_balance_max"] <= crit_val("spec_mass_balance_max", 110.0))
        add("Specificity", "Mass balance range (stressed samples)",
            f"{sp['mass_balance_min']:.1f} to {sp['mass_balance_max']:.1f} %",
            f"{crit_val('spec_mass_balance_min', 90.0):.1f} to {crit_val('spec_mass_balance_max', 110.0):.1f} %",
            mb_ok)

    # ---- Robustness
    if res.get("rob"):
        rb = res["rob"]
        add("Robustness", "Max assay difference from nominal",
            f"{rb['max_delta_assay_pct']:.2f} %",
            f"<= {crit_val('robustness_assay_diff_max', 2.0):.1f} %",
            rb["max_delta_assay_pct"] <= crit_val("robustness_assay_diff_max", 2.0))
        add("Robustness", "Worst-case resolution",
            f"{rb['worst_resolution_min']:.2f}",
            f">= {crit_val('robustness_resolution_min', 1.5):.1f}",
            rb["worst_resolution_min"] >= crit_val("robustness_resolution_min", 1.5))
        add("Robustness", "Worst-case tailing factor",
            f"{rb['worst_tailing_max']:.2f}",
            f"<= {crit_val('robustness_tailing_max', 2.0):.1f}",
            rb["worst_tailing_max"] <= crit_val("robustness_tailing_max", 2.0))

    # ---- Solution stability
    if res.get("stab"):
        st = res["stab"]
        add("Solution stability", "Minimum recovery vs initial",
            f"{st['min_recovery_pct']:.2f} %",
            f">= {crit_val('stability_recovery_min', 95.0):.1f} %",
            st["min_recovery_pct"] >= crit_val("stability_recovery_min", 95.0))
        add("Solution stability", "Maximum recovery vs initial",
            f"{st['max_recovery_pct']:.2f} %",
            f"<= {crit_val('stability_recovery_max', 105.0):.1f} %",
            st["max_recovery_pct"] <= crit_val("stability_recovery_max", 105.0))
        add("Solution stability", "Max absolute trend (%/h)",
            f"{st['max_abs_trend_pct_per_h']:.3f} %/h",
            f"<= {crit_val('stability_max_trend_pct_per_h', 0.15):.2f} %/h",
            st["max_abs_trend_pct_per_h"] <= crit_val("stability_max_trend_pct_per_h", 0.15))

    return rows


# ------------------------------------------------------------------ charts
def _style(ax):
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTE, labelsize=9)


def make_charts(res: dict, out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    li, ac, pr = res["lin"], res["acc"], res["prec"]
    paths = {}

    # 1. Calibration curve
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    xs = np.linspace(li["x"].min() * 0.9, li["x"].max() * 1.05, 50)
    ax.plot(xs, li["intercept"] + li["slope"] * xs, color=DARK, lw=2, label="OLS fit")
    if res.get("wls"):
        w = res["wls"]["best"]
        ax.plot(xs, w["intercept"] + w["slope"] * xs, color=YEL, lw=1.5, ls="--",
                label=f"WLS ({w['weighting']})")
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.scatter(li["x"], li["y"], color=GREEN, zorder=3, s=36)
    ax.set_xlabel("Concentration (ug/mL)", color=MUTE)
    ax.set_ylabel("Peak area", color=MUTE)
    ax.ticklabel_format(axis="y", style="sci", scilimits=(6, 6))
    ax.set_title("Calibration curve", loc="left", fontweight="bold", color=DARK)
    ax.text(0.04, 0.88, f"y = {li['slope']:.1f}x + {li['intercept']:.0f}\nR$^2$ = {li['r2']:.5f}",
            transform=ax.transAxes, va="top", fontsize=9.5, fontweight="bold", color=DARK)
    _style(ax)
    fig.tight_layout()
    paths["calibration"] = out / "chart_calibration.png"
    fig.savefig(paths["calibration"], dpi=200)
    plt.close(fig)

    # 2. Residuals
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.axhline(0, color=DARK, lw=1.2)
    ax.scatter(li["x"], li["resid"], color=GREEN, s=36, zorder=3)
    ax.set_xlabel("Concentration (ug/mL)", color=MUTE)
    ax.set_ylabel("Residual (peak area)", color=MUTE)
    ax.set_title("Residuals (should scatter randomly)", loc="left", fontweight="bold", color=DARK)
    _style(ax)
    fig.tight_layout()
    paths["residuals"] = out / "chart_residuals.png"
    fig.savefig(paths["residuals"], dpi=200)
    plt.close(fig)

    # 3. Accuracy
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    rows = ac["rows"]
    ax.axhspan(res["criteria"].get("recovery_min", 98.0),
               res["criteria"].get("recovery_max", 102.0),
               color=GREEN, alpha=0.12, label="Acceptance range")
    for i, (lvl, g) in enumerate(rows.groupby("level_pct")):
        ax.scatter([i] * len(g), g["recovery"], color=GREEN, s=50, zorder=3)
        ax.hlines(g["recovery"].mean(), i - 0.25, i + 0.25, color=DARK, lw=2.4, zorder=4)
    ax.set_xticks(range(len(rows["level_pct"].unique())))
    ax.set_xticklabels([f"{int(l)} %" for l in sorted(rows["level_pct"].unique())])
    ax.set_ylabel("Recovery (%)", color=MUTE)
    ax.set_title("Accuracy: recovery at each level", loc="left", fontweight="bold", color=DARK)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    _style(ax)
    fig.tight_layout()
    paths["accuracy"] = out / "chart_accuracy.png"
    fig.savefig(paths["accuracy"], dpi=200)
    plt.close(fig)

    # 4. Precision
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    d = pr["rows"]
    for i, (study, col) in enumerate((("Repeatability", GREEN), ("Intermediate", YEL))):
        v = d[d["study"] == study]["assay_pct"]
        ax.scatter([i] * len(v), v, color=col, s=50, zorder=3,
                   edgecolor=DARK, linewidth=0.6)
        ax.hlines(v.mean(), i - 0.25, i + 0.25, color=DARK, lw=2.4, zorder=4)
    ax.axhspan(98, 102, color=GREEN, alpha=0.12)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Repeatability\n(day 1)", "Intermediate\n(day 2)"])
    ax.set_ylabel("Assay (% of nominal)", color=MUTE)
    ax.set_title("Precision: six preparations per study", loc="left", fontweight="bold", color=DARK)
    _style(ax)
    fig.tight_layout()
    paths["precision"] = out / "chart_precision.png"
    fig.savefig(paths["precision"], dpi=200)
    plt.close(fig)

    # 5. Specificity (if present)
    if res.get("spec"):
        sp = res["spec"]
        sdf = sp["rows"]
        stressed = sdf[sdf["sample_type"].str.lower().str.startswith("stressed")]
        fig, ax = plt.subplots(figsize=(5.6, 3.6))
        if not stressed.empty:
            labels = stressed["sample_type"].str.replace("Stressed_", "", regex=False)
            y_pos = np.arange(len(stressed))
            ax.barh(y_pos, stressed["mass_balance_pct"], color=GREEN, alpha=0.75,
                    edgecolor=DARK, height=0.55)
            ax.set_yticks(y_pos)
            ax.set_yticklabels(labels)
            ax.axvline(res["criteria"].get("spec_mass_balance_min", 90.0),
                       color=RED, ls="--", lw=1.2)
            ax.axvline(res["criteria"].get("spec_mass_balance_max", 110.0),
                       color=RED, ls="--", lw=1.2)
            ax.set_xlim(80, 115)
            ax.set_xlabel("Mass balance (%)", color=MUTE)
        ax.set_title("Specificity: forced-degradation mass balance", loc="left",
                     fontweight="bold", color=DARK)
        _style(ax)
        fig.tight_layout()
        paths["specificity"] = out / "chart_specificity.png"
        fig.savefig(paths["specificity"], dpi=200)
        plt.close(fig)

    # 6. Robustness tornado-style chart (if present)
    if res.get("rob"):
        rb = res["rob"]
        rdf = rb["rows"]
        fig, ax = plt.subplots(figsize=(5.6, 3.6))
        params = [p["parameter"] for p in rb["per_parameter"]]
        deltas = [p["max_delta_assay_pct"] for p in rb["per_parameter"]]
        y_pos = np.arange(len(params))
        ax.barh(y_pos, deltas, color=YEL, edgecolor=DARK, height=0.55)
        ax.axvline(res["criteria"].get("robustness_assay_diff_max", 2.0),
                   color=RED, ls="--", lw=1.2, label="Limit")
        ax.set_yticks(y_pos)
        ax.set_yticklabels(params)
        ax.set_xlabel("Max |Assay difference| (%)", color=MUTE)
        ax.set_title("Robustness sensitivity by parameter", loc="left",
                     fontweight="bold", color=DARK)
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        _style(ax)
        fig.tight_layout()
        paths["robustness"] = out / "chart_robustness.png"
        fig.savefig(paths["robustness"], dpi=200)
        plt.close(fig)

    # 7. Solution stability trend (if present)
    if res.get("stab"):
        st = res["stab"]
        stdf = st["rows"]
        fig, ax = plt.subplots(figsize=(5.6, 3.6))
        colors_map = {"Autosampler": GREEN, "Bench": YEL}
        for cond, g in stdf.groupby("condition"):
            col = colors_map.get(cond, DARK)
            ax.scatter(g["time_h"], g["measured_pct_initial"], color=col,
                       s=46, zorder=3, label=cond)
            fit = stats.linregress(g["time_h"], g["measured_pct_initial"])
            xs = np.linspace(g["time_h"].min(), g["time_h"].max(), 50)
            ax.plot(xs, fit.intercept + fit.slope * xs, color=col, lw=1.5)
        ax.axhline(res["criteria"].get("stability_recovery_min", 95.0),
                   color=RED, ls="--", lw=1.2)
        ax.axhline(res["criteria"].get("stability_recovery_max", 105.0),
                   color=RED, ls="--", lw=1.2)
        ax.set_xlabel("Time (h)", color=MUTE)
        ax.set_ylabel("Recovery vs initial (%)", color=MUTE)
        ax.set_title("Solution stability over time", loc="left", fontweight="bold", color=DARK)
        ax.legend(frameon=False, fontsize=8, loc="lower left")
        _style(ax)
        fig.tight_layout()
        paths["stability"] = out / "chart_stability.png"
        fig.savefig(paths["stability"], dpi=200)
        plt.close(fig)

    return paths


# ------------------------------------------------------------------ PDF report
def build_report(res: dict, rows: list[dict], charts: dict, path: Path, meta: dict) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Image, PageBreak, Paragraph,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)

    g, dk = colors.HexColor(GREEN), colors.HexColor(DARK)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=9, leading=12.5,
                          textColor=colors.HexColor("#1F2937"))
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor(MUTE))
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=dk)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, leading=16,
                        textColor=dk, spaceBefore=10, spaceAfter=5)
    cell = ParagraphStyle("c", parent=body, fontSize=8.4, leading=10.5)
    cellb = ParagraphStyle("cb", parent=cell, fontName="Helvetica-Bold")
    cellw = ParagraphStyle("cw", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    W = A4[0] - 36 * mm

    def tbl(data, widths, status_col=None):
        t = Table([[Paragraph(str(v), cellw if i == 0 else cell) for v in r]
                   for i, r in enumerate(data)], colWidths=widths, repeatRows=1)
        st = [("BACKGROUND", (0, 0), (-1, 0), dk),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
              ("TOPPADDING", (0, 0), (-1, -1), 4),
              ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
              ("LEFTPADDING", (0, 0), (-1, -1), 6)]
        for i in range(1, len(data)):
            if i % 2 == 0:
                st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F6FBF8")))
            if status_col is not None:
                s = str(data[i][status_col])
                colr = {"PASS": "#C6EFCE", "FAIL": "#FFC7CE",
                        "REPORTED": "#E5E7EB", "VALID": "#C6EFCE",
                        "INVALID": "#FFC7CE"}.get(s)
                if colr:
                    st.append(("BACKGROUND", (status_col, i), (status_col, i),
                               colors.HexColor(colr)))
        t.setStyle(TableStyle(st))
        return t

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor(MUTE))
        canvas.drawString(
            18 * mm, 10 * mm,
            f"{meta['title']} | Generated by {AUTHOR} | v{SOFTWARE_VERSION} | {date.today():%Y-%m-%d}"
        )
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.setFillColor(g)
        canvas.rect(0, A4[1] - 6 * mm, A4[0], 6 * mm, stroke=0, fill=1)
        canvas.restoreState()

    li, ac, pr, ss = res["lin"], res["acc"], res["prec"], res["ss"]
    n_pass = sum(r["status"] == "PASS" for r in rows)
    n_fail = sum(r["status"] == "FAIL" for r in rows)
    n_valid_pass = sum(r["status"] in ("PASS", "VALID") for r in rows)
    n_invalid = sum(r["status"] in ("FAIL", "INVALID") for r in rows)

    story = [
        Spacer(1, 6),
        Paragraph("Method Validation Report", h1),
        Paragraph(meta["method"],
                  ParagraphStyle("sub", parent=body, fontSize=11,
                                 textColor=colors.HexColor(MUTE), spaceAfter=8)),
    ]

    banner = Table([[Paragraph(
        f"SIMULATED DATA DEMONSTRATION | Developed by {AUTHOR} | "
        f"Software v{SOFTWARE_VERSION}",
        ParagraphStyle("bn", parent=cell, textColor=dk, fontName="Helvetica-Bold")
    )]], colWidths=[W])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF4CC")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [banner, Spacer(1, 8)]

    info = [
        ["Analyte", meta["analyte"], "Technique", meta["technique"]],
        ["Test concentration", f"{NOMINAL:.0f} ug/mL (100 % level)",
         "Levels tested", " / ".join(f"{int(x)} %" for x in li["levels"])],
        ["Analyst", meta["analyst"], "Report date", f"{date.today():%Y-%m-%d}"],
    ]
    t = Table([[Paragraph(str(v), cellb if j % 2 == 0 else cell)
                for j, v in enumerate(r)] for r in info],
              colWidths=[W * .2, W * .3, W * .2, W * .3])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF9F3")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EEF9F3")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [t, Paragraph("1. Summary of results", h2)]

    data = [["Parameter", "Result", "Acceptance criterion", "Status"]] + \
           [[f"{r['group']}: {r['parameter']}", r["result"], r["criterion"], r["status"]]
            for r in rows]
    story.append(tbl(data, [W * .43, W * .20, W * .24, W * .13], status_col=3))
    story += [
        Spacer(1, 6),
        Paragraph(
            f"<b>{n_pass}</b> criteria passed, <b>{n_fail}</b> failed "
            f"(pass/invalid gate count: {n_valid_pass} passed, {n_invalid} failed). "
            "Acceptance criteria are set by the laboratory SOP or validation protocol.",
            small
        ),
        Spacer(1, 6),
    ]

    # Provenance table
    prov = res.get("provenance", {})
    prov_rows = [
        ["Provenance / Data integrity", "Record"],
        ["Author / Developer", prov.get("author", AUTHOR)],
        ["Software version", f"v{prov.get('software_version', SOFTWARE_VERSION)}"],
        ["Generated (UTC)", prov.get("generated_at_utc", "")],
        ["Criteria file SHA-256", prov.get("criteria_sha256", "")[:32] + "..."],
    ]
    for fname, sha in prov.get("input_files", {}).items():
        prov_rows.append([f"Input: {fname}", sha[:32] + "..."])
    story.append(tbl(prov_rows, [W * .35, W * .65]))
    story.append(PageBreak())

    # 2. System suitability
    story += [Paragraph("2. System suitability", h2)]
    sdf = ss["rows"]
    data = [["Injection", "Retention time (min)", "Peak area", "Tailing factor",
             "Theoretical plates", "Resolution"]] + \
           [[int(r.injection), f"{r.retention_time_min:.3f}", f"{int(r.peak_area):,}",
             f"{r.tailing_factor:.2f}", f"{int(r.theoretical_plates):,}",
             f"{r.resolution:.2f}"] for r in sdf.itertuples()]
    story += [tbl(data, [W / 6] * 6), Spacer(1, 4),
              Paragraph(
                  f"Peak area %RSD = {ss['area_rsd']:.2f} %, retention time %RSD = "
                  f"{ss['rt_rsd']:.2f} % (n = {ss['n']}).",
                  small
              )]

    # 3. Linearity + WLS
    story += [Paragraph("3. Linearity, range, LOD and LOQ", h2)]
    data = [
        ["Statistic", "Value"],
        ["Slope (S)", f"{li['slope']:.1f}  (95 % CI {li['slope_ci'][0]:.1f} to {li['slope_ci'][1]:.1f})"],
        ["Intercept", f"{li['intercept']:.0f}  ({li['intercept_pct']:.2f} % of the 100 % response)"],
        ["Correlation coefficient (r)", f"{li['r']:.5f}"],
        ["Coefficient of determination (R-squared)", f"{li['r2']:.5f}"],
        ["Residual standard deviation (sigma)", f"{li['syx']:.0f}"],
        ["LOD = 3.3 x sigma / S", f"{li['lod']:.2f} ug/mL"],
        ["LOQ = 10 x sigma / S", f"{li['loq']:.2f} ug/mL"],
        ["Points used", f"{li['n']} ({len(li['levels'])} levels x 3 injections)"],
    ]
    story.append(tbl(data, [W * .45, W * .55]))
    story += [Spacer(1, 8),
              Table([[Image(str(charts["calibration"]), W * .49, W * .49 * 3.6 / 5.6),
                      Image(str(charts["residuals"]), W * .49, W * .49 * 3.6 / 5.6)]],
                    colWidths=[W * .5, W * .5])]

    if res.get("wls"):
        story += [Paragraph("3.1 Weighted regression model selection", h2),
                  Paragraph(
                      "Because HPLC detector variance increases with concentration, "
                      "candidate weightings (1, 1/x, 1/x², 1/y, 1/y²) are compared on "
                      "back-calculated concentration bias. The selected model minimizes "
                      "maximum absolute % bias across calibration standards.",
                      body)]
        wls_rows = [["Weighting", "Slope", "Intercept", "Weighted R²",
                     "Max bias (%)", "LLOQ bias (%)"]] + \
                   [[m["weighting"], f"{m['slope']:.1f}", f"{m['intercept']:.0f}",
                     f"{m['r2_weighted']:.5f}", f"{m['max_abs_bias_pct']:.2f}",
                     f"{m['llq_bias_pct']:.2f}"]
                    for m in res["wls"]["comparison"]]
        story.append(tbl(wls_rows, [W * .14, W * .16, W * .16, W * .18, W * .18, W * .18]))
        best_w = res["wls"]["best"]
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"Selected weighting: <b>{best_w['weighting']}</b> "
            f"(max bias {best_w['max_abs_bias_pct']:.2f} %, "
            f"LLOQ bias {best_w['llq_bias_pct']:.2f} %).",
            small
        ))

    # 4. Accuracy
    story += [PageBreak(), Paragraph("4. Accuracy (recovery)", h2)]
    data = [["Level", "Added (ug/mL)", "Found (ug/mL)", "Recovery (%)"]] + \
           [[f"{int(r.level_pct)} % (prep {int(r.replicate)})",
             f"{r.added_ug_ml:.1f}", f"{r.found:.2f}", f"{r.recovery:.1f}"]
            for r in ac["rows"].itertuples()]
    story.append(tbl(data, [W * .34, W * .22, W * .22, W * .22]))
    story.append(Spacer(1, 6))
    data = [["Level", "n", "Mean recovery (%)", "SD", "%RSD"]] + \
           [[f"{lv['level_pct']} %", lv["n"], f"{lv['mean']:.1f}",
             f"{lv['sd']:.2f}", f"{lv['rsd']:.2f}"] for lv in ac["per_level"]] + \
           [["All levels", ac["n"], f"{ac['overall_mean']:.1f}",
             f"{ac['overall_sd']:.2f}", f"{ac['overall_rsd']:.2f}"]]
    story += [tbl(data, [W * .24, W * .12, W * .26, W * .19, W * .19]), Spacer(1, 3),
              Paragraph(
                  f"95 % confidence interval of the overall mean recovery: "
                  f"{ac['ci'][0]:.1f} to {ac['ci'][1]:.1f} %.",
                  small
              ), Spacer(1, 6),
              Image(str(charts["accuracy"]), W * .55, W * .55 * 3.6 / 5.6)]

    # 5. Precision
    story += [PageBreak(), Paragraph("5. Precision", h2)]
    data = [
        ["Study", "n", "Mean assay (%)", "SD", "%RSD"],
        ["Repeatability (day 1)", pr["repeatability"]["n"],
         f"{pr['repeatability']['mean']:.2f}", f"{pr['repeatability']['sd']:.2f}",
         f"{pr['repeatability']['rsd']:.2f}"],
        ["Intermediate (day 2)", pr["intermediate"]["n"],
         f"{pr['intermediate']['mean']:.2f}", f"{pr['intermediate']['sd']:.2f}",
         f"{pr['intermediate']['rsd']:.2f}"],
        ["All 12 preparations", pr["combined"]["n"],
         f"{pr['combined']['mean']:.2f}", f"{pr['combined']['sd']:.2f}",
         f"{pr['combined']['rsd']:.2f}"],
    ]
    story += [
        tbl(data, [W * .34, W * .1, W * .24, W * .16, W * .16]),
        Spacer(1, 4),
        Paragraph(
            f"Difference between means: {pr['mean_difference']:.2f} %. "
            f"F-test p = {pr['p_f']:.3f} (variances), "
            f"t-test p = {pr['p_t']:.3f} (means).",
            small
        ),
        Spacer(1, 8),
        Image(str(charts["precision"]), W * .55, W * .55 * 3.6 / 5.6),
    ]

    # 6. Specificity
    if res.get("spec"):
        sp = res["spec"]
        story += [PageBreak(), Paragraph("6. Specificity", h2)]
        story.append(Paragraph(
            "Specificity was evaluated by comparing blank and placebo responses at "
            "the analyte retention time, checking peak purity and resolution, and "
            "performing forced-degradation mass-balance assessment.", body))
        srows = [["Sample Type", "Sample ID", "Resolution", "Tailing",
                  "Purity", "Mass Balance (%)"]] + \
                [[r.sample_type, r.sample_id, f"{r.resolution:.2f}",
                  f"{r.tailing_factor:.2f}", "Yes" if bool(r.peak_purity_pass) else "No",
                  f"{r.mass_balance_pct:.1f}"] for r in sp["rows"].itertuples()]
        story.append(tbl(srows, [W * .22, W * .14, W * .14, W * .12, W * .12, W * .26]))
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"Max blank/placebo interference = {sp['max_interference_pct']:.2f} % of "
            f"reference area; minimum resolution = {sp['min_resolution']:.2f}; "
            f"mass balance range = {sp['mass_balance_min']:.1f}–{sp['mass_balance_max']:.1f} %.",
            small
        ))
        if "specificity" in charts:
            story.append(Spacer(1, 6))
            story.append(Image(str(charts["specificity"]), W * .58, W * .58 * 3.6 / 5.6))

    # 7. Robustness
    if res.get("rob"):
        rb = res["rob"]
        story += [PageBreak(), Paragraph("7. Robustness", h2)]
        story.append(Paragraph(
            "Robustness was assessed by deliberate small variations in chromatographic "
            "parameters around nominal conditions and monitoring assay change and "
            "system suitability.", body))
        rrows = [["Parameter", "Worst Level (Setting)", "Max |ΔAssay| (%)",
                  "Min Resolution", "Max Tailing", "Min Plates"]] + \
                [[p["parameter"], f"{p['worst_level']} ({p['worst_setting']})",
                  f"{p['max_delta_assay_pct']:.2f}", f"{p['min_resolution']:.2f}",
                  f"{p['max_tailing']:.2f}", f"{p['min_plates']:.0f}"]
                 for p in rb["per_parameter"]]
        story.append(tbl(rrows, [W * .20, W * .20, W * .18, W * .14, W * .14, W * .14]))
        if "robustness" in charts:
            story.append(Spacer(1, 6))
            story.append(Image(str(charts["robustness"]), W * .58, W * .58 * 3.6 / 5.6))

    # 8. Solution stability
    if res.get("stab"):
        st = res["stab"]
        story += [PageBreak(), Paragraph("8. Solution stability", h2)]
        story.append(Paragraph(
            "Solution stability was assessed over time under autosampler and bench-top "
            "storage conditions by comparing peak responses to the initial time point "
            "and fitting a linear trend.", body))
        strows = [["Condition", "n", "Max Time (h)", "Min Recovery (%)",
                   "Max Recovery (%)", "Trend (%/h)"]] + \
                 [[c["condition"], c["n"], f"{c['max_time_h']:.0f}",
                   f"{c['min_recovery_pct']:.2f}", f"{c['max_recovery_pct']:.2f}",
                   f"{c['trend_pct_per_h']:+.3f}"] for c in st["per_condition"]]
        story.append(tbl(strows, [W * .18, W * .08, W * .16, W * .18, W * .18, W * .22]))
        if "stability" in charts:
            story.append(Spacer(1, 6))
            story.append(Image(str(charts["stability"]), W * .58, W * .58 * 3.6 / 5.6))

    # 9. Conclusion
    story += [Paragraph("9. Conclusion", h2)]
    if n_fail == 0 and n_invalid == 0:
        conclusion = (
            f"For this simulated dataset, all {n_pass} numeric acceptance criteria "
            "were met and the system suitability gate passed. In a real study, state "
            "the conclusion against the approved protocol, include instrument/column "
            "identification, and obtain approval from the responsible analytical scientist."
        )
    else:
        conclusion = (
            f"For this simulated dataset, {n_invalid} checks failed or were invalid "
            f"({n_pass} numeric criteria passed). Review the failed rows in Section 1 "
            "before method release or routine use."
        )
    story += [
        Paragraph(conclusion, body),
        Spacer(1, 8),
        Paragraph(f"Report prepared by {AUTHOR}.",
                  ParagraphStyle("sign", parent=small, fontName="Helvetica-Bold")),
    ]

    SimpleDocTemplate(
        str(path), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title=meta["title"], author=AUTHOR
    ).build(story, onFirstPage=footer, onLaterPages=footer)


# ------------------------------------------------------------------ main
def run(data_dir: str, criteria_path: str, out_dir: str, meta: dict | None = None) -> dict:
    """Run the full validation calculation and write the report."""
    meta = {
        "title": "Method Validation Report",
        "method": "HPLC assay (simulated example)",
        "analyte": "Compound X (simulated)",
        "technique": "RP-HPLC with UV detection (simulated)",
        "analyst": AUTHOR,
        "author": AUTHOR,
        **(meta or {}),
    }
    data_dir_p = Path(data_dir)
    criteria_p = Path(criteria_path)
    data = load_data(data_dir_p)
    crit = load_criteria(criteria_p)

    lin = linearity(data["linearity"])
    wls_best, wls_comparison = select_weighting(data["linearity"])

    res: dict = {
        "lin": lin,
        "wls": {"best": wls_best, "comparison": wls_comparison},
        "criteria": crit,
        "acc": accuracy(data["accuracy"], lin["slope"], lin["intercept"]),
        "prec": precision(data["precision"], lin["slope"], lin["intercept"]),
        "ss": system_suitability(data["system_suitability"]),
    }

    if "specificity" in data:
        res["spec"] = specificity(data["specificity"])
    if "robustness" in data:
        res["rob"] = robustness(data["robustness"])
    if "solution_stability" in data:
        res["stab"] = solution_stability(data["solution_stability"])

    rows = evaluate(res, crit)
    res["rows"] = rows

    # Provenance
    input_hashes = {}
    for csv_file in sorted(data_dir_p.glob("*.csv")):
        input_hashes[csv_file.name] = file_sha256(csv_file)
    res["provenance"] = {
        "author": AUTHOR,
        "software_version": SOFTWARE_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "criteria_sha256": file_sha256(criteria_p),
        "input_files": input_hashes,
    }

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    charts = make_charts(res, out)
    build_report(res, rows, charts, out / "Method_Validation_Report.pdf", meta)

    summary = {
        "provenance": res["provenance"],
        "evaluation": rows,
        "linearity": {
            k: v for k, v in lin.items()
            if k not in ("x", "y", "resid", "back_calc", "pct_bias")
        },
        "weighted_regression": {
            "selected": wls_best["weighting"],
            "max_abs_bias_pct": wls_best["max_abs_bias_pct"],
            "llq_bias_pct": wls_best["llq_bias_pct"],
            "comparison": wls_comparison,
        },
        "accuracy": {
            "per_level": res["acc"]["per_level"],
            "overall_mean": res["acc"]["overall_mean"],
        },
        "precision": {k: v for k, v in res["prec"].items() if k != "rows"},
    }
    if "spec" in res:
        summary["specificity"] = {k: v for k, v in res["spec"].items() if k != "rows"}
    if "rob" in res:
        summary["robustness"] = {k: v for k, v in res["rob"].items() if k != "rows"}
    if "stab" in res:
        summary["solution_stability"] = {k: v for k, v in res["stab"].items() if k != "rows"}

    (out / "validation_summary.json").write_text(
        json.dumps(summary, indent=2, default=_json_default)
    )

    pd.DataFrame(rows).to_csv(out / "validation_summary.csv", index=False)
    return res

def main() -> None:
    p = argparse.ArgumentParser(description="Analytical method validation calculations and report")
    p.add_argument("--data", default="data",
                   help="folder with linearity.csv, accuracy.csv, precision.csv, system_suitability.csv, etc.")
    p.add_argument("--criteria", default="data/criteria.csv", help="acceptance criteria CSV")
    p.add_argument("--out", default="output", help="output folder")
    p.add_argument("--import-cds", dest="import_cds", default=None,
                   help="optional path to a CDS export (CSV or .cdf) to inspect/import")
    p.add_argument("--vendor", default="auto", help="CDS vendor profile (auto, empower, chemstation, labsolutions, generic)")
    a = p.parse_args()

    if a.import_cds:
        from importers import import_cds_export
        df = import_cds_export(a.import_cds, vendor=a.vendor)
        out_p = Path(a.data) / "cds_imported_peaks.csv"
        df.to_csv(out_p, index=False)
        print(f"Imported {len(df)} peaks from {a.import_cds} -> {out_p}")

    res = run(a.data, a.criteria, a.out)
    for r in res["rows"]:
        print(f"{r['status']:<9} {r['group']}: {r['parameter']} = {r['result']}  (criterion {r['criterion']})")
    print(f"Report saved to {Path(a.out) / 'Method_Validation_Report.pdf'}")


if __name__ == "__main__":
    main()