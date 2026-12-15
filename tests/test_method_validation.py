import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import method_validation as mv  # noqa: E402


def lin_df(slope=20000.0, intercept=500.0, noise=None):
    rows = []
    rng = np.random.default_rng(1)
    for pct in (50, 80, 100, 120, 150):
        for inj in (1, 2, 3):
            c = float(pct)
            area = intercept + slope * c + (0 if noise is None else rng.normal(0, noise))
            rows.append(dict(level_pct=pct, conc_ug_ml=c, injection=inj, peak_area=area))
    return pd.DataFrame(rows)


def test_perfect_line_is_recovered_exactly():
    r = mv.linearity(lin_df())
    assert r["slope"] == pytest.approx(20000.0)
    assert r["intercept"] == pytest.approx(500.0)
    assert r["r"] == pytest.approx(1.0)
    assert r["syx"] == pytest.approx(0.0, abs=1e-6)


def test_regression_matches_numpy():
    df = lin_df(noise=800)
    r = mv.linearity(df)
    slope, intercept = np.polyfit(df.conc_ug_ml, df.peak_area, 1)
    assert r["slope"] == pytest.approx(slope)
    assert r["intercept"] == pytest.approx(intercept)


def test_lod_and_loq_follow_the_ich_formulas():
    r = mv.linearity(lin_df(noise=800))
    assert r["lod"] == pytest.approx(3.3 * r["syx"] / r["slope"])
    assert r["loq"] == pytest.approx(10 * r["syx"] / r["slope"])
    assert r["loq"] / r["lod"] == pytest.approx(10 / 3.3)


def test_accuracy_recovery_is_computed_from_the_calibration_line():
    df = pd.DataFrame(dict(level_pct=[80] * 3 + [100] * 3 + [120] * 3, replicate=[1, 2, 3] * 3,
                           added_ug_ml=[80.0] * 3 + [100.0] * 3 + [120.0] * 3))
    df["peak_area"] = 2.0 * df.added_ug_ml * 0.99 + 10.0        # slope 2, intercept 10, true recovery 99 %
    a = mv.accuracy(df, slope=2.0, intercept=10.0)
    assert all(lv["mean"] == pytest.approx(99.0) for lv in a["per_level"])
    assert a["overall_mean"] == pytest.approx(99.0)


def test_precision_rsd_and_difference_of_means():
    areas1 = [198000, 200000, 202000, 199000, 201000, 200000]
    areas2 = [196000, 198000, 200000, 197000, 199000, 198000]
    df = pd.DataFrame(dict(study=["Repeatability"] * 6 + ["Intermediate"] * 6, preparation=list(range(1, 7)) * 2,
                           peak_area=areas1 + areas2))
    p = mv.precision(df, slope=2000.0, intercept=0.0)          # found = area / 2000, assay = found / 100 * 100
    assay1 = np.array(areas1) / 2000.0
    assert p["repeatability"]["mean"] == pytest.approx(assay1.mean())
    assert p["repeatability"]["rsd"] == pytest.approx(assay1.std(ddof=1) / assay1.mean() * 100)
    assert p["mean_difference"] == pytest.approx(abs(assay1.mean() - (np.array(areas2) / 2000.0).mean()))
    assert 0 <= p["p_t"] <= 1 and 0 <= p["p_f"] <= 1


def test_system_suitability_statistics():
    df = pd.DataFrame(dict(injection=range(1, 7), retention_time_min=[4.6] * 6, peak_area=[100, 101, 99, 100, 102, 98],
                           tailing_factor=[1.1, 1.2, 1.3, 1.1, 1.2, 1.4], theoretical_plates=[8000, 7900, 7800, 8100, 8200, 7700],
                           resolution=[3.0, 3.1, 3.2, 3.3, 3.0, 2.9]))
    s = mv.system_suitability(df)
    assert s["rt_rsd"] == pytest.approx(0.0)
    assert s["tailing_max"] == 1.4 and s["plates_min"] == 7700 and s["resolution_min"] == 2.9
    assert s["area_rsd"] == pytest.approx(np.std([100, 101, 99, 100, 102, 98], ddof=1) / 100 * 100)


def test_sample_data_passes_and_a_strict_limit_fails(tmp_path):
    res = mv.run(ROOT / "data", ROOT / "data" / "criteria.csv", tmp_path)
    statuses = {r["parameter"]: r["status"] for r in res["rows"]}
    assert "FAIL" not in statuses.values()
    assert (tmp_path / "Method_Validation_Report.pdf").stat().st_size > 10000
    strict = mv.load_criteria(ROOT / "data" / "criteria.csv")
    strict["repeatability_rsd_max"] = 0.1                           # impossible limit, must fail
    rows = mv.evaluate(res, strict)
    assert any(r["status"] == "FAIL" and "Repeatability" in r["parameter"] for r in rows)
