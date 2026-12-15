"""Create SIMULATED HPLC-style validation data (no real samples or instruments).

Writes the CSV files used by the toolkit into the data/ folder.
Run:  python generate_sample_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)

SLOPE, INTERCEPT = 21480.0, 950.0          # "true" detector response of the simulated method
NOMINAL = 100.0                              # test concentration, ug/mL


def area_for(conc):
    """Peak area for a concentration, with small relative and absolute noise."""
    true = INTERCEPT + SLOPE * conc
    return true + rng.normal(0, 0.004 * true) + rng.normal(0, 600)


# ---- linearity: 5 levels x 3 injections
rows = []
for pct in (50, 80, 100, 120, 150):
    conc = NOMINAL * pct / 100
    for inj in (1, 2, 3):
        rows.append(dict(level_pct=pct, conc_ug_ml=conc, injection=inj,
                         peak_area=round(area_for(conc))))
pd.DataFrame(rows).to_csv(OUT / "linearity.csv", index=False)

# ---- accuracy: spiked recovery at 80, 100, 120 % x 3 preparations
rows = []
for pct in (80, 100, 120):
    added = NOMINAL * pct / 100
    for rep in (1, 2, 3):
        rec = rng.normal(99.6, 0.7) / 100
        rows.append(dict(level_pct=pct, replicate=rep, added_ug_ml=added,
                         peak_area=round(area_for(added * rec))))
pd.DataFrame(rows).to_csv(OUT / "accuracy.csv", index=False)

# ---- precision: repeatability (day 1) and intermediate precision (day 2)
rows = []
for study, mean_rec, sd_rec in (("Repeatability", 100.1, 0.6), ("Intermediate", 99.4, 0.8)):
    for prep in range(1, 7):
        rec = rng.normal(mean_rec, sd_rec) / 100
        rows.append(dict(study=study, preparation=prep,
                         peak_area=round(area_for(NOMINAL * rec))))
pd.DataFrame(rows).to_csv(OUT / "precision.csv", index=False)

# ---- system suitability: 6 replicate injections of the standard
rows = []
for inj in range(1, 7):
    rows.append(dict(injection=inj,
                     retention_time_min=round(rng.normal(4.62, 0.018), 3),
                     peak_area=round(area_for(NOMINAL)),
                     tailing_factor=round(rng.normal(1.18, 0.025), 2),
                     theoretical_plates=round(rng.normal(7800, 140)),
                     resolution=round(rng.normal(3.4, 0.07), 2)))
pd.DataFrame(rows).to_csv(OUT / "system_suitability.csv", index=False)

# ---- specificity: blank, placebo, reference, and forced degradation
ref_area = round(area_for(NOMINAL))
spec_rows = [
    dict(sample_type="Blank", sample_id="BLK-1", analyte_peak_area=0,
         interfering_peak_area=4200, resolution=3.1, tailing_factor=1.05,
         theoretical_plates=7400, peak_purity_pass=True, mass_balance_pct=100.0),
    dict(sample_type="Blank", sample_id="BLK-2", analyte_peak_area=0,
         interfering_peak_area=3900, resolution=3.2, tailing_factor=1.04,
         theoretical_plates=7500, peak_purity_pass=True, mass_balance_pct=100.0),
    dict(sample_type="Placebo", sample_id="PLB-1", analyte_peak_area=0,
         interfering_peak_area=5100, resolution=3.0, tailing_factor=1.08,
         theoretical_plates=7300, peak_purity_pass=True, mass_balance_pct=100.0),
    dict(sample_type="Reference", sample_id="REF-1", analyte_peak_area=ref_area,
         interfering_peak_area=0, resolution=3.4, tailing_factor=1.18,
         theoretical_plates=7800, peak_purity_pass=True, mass_balance_pct=100.0),
    dict(sample_type="Stressed_Acid", sample_id="SA-1",
         analyte_peak_area=round(ref_area * 0.946), interfering_peak_area=18000,
         resolution=2.45, tailing_factor=1.21, theoretical_plates=7600,
         peak_purity_pass=True, mass_balance_pct=96.2),
    dict(sample_type="Stressed_Base", sample_id="SB-1",
         analyte_peak_area=round(ref_area * 0.952), interfering_peak_area=16500,
         resolution=2.38, tailing_factor=1.19, theoretical_plates=7550,
         peak_purity_pass=True, mass_balance_pct=97.1),
    dict(sample_type="Stressed_Oxidative", sample_id="SO-1",
         analyte_peak_area=round(ref_area * 0.934), interfering_peak_area=21000,
         resolution=2.15, tailing_factor=1.24, theoretical_plates=7400,
         peak_purity_pass=True, mass_balance_pct=94.6),
    dict(sample_type="Stressed_Thermal", sample_id="ST-1",
         analyte_peak_area=round(ref_area * 0.958), interfering_peak_area=14000,
         resolution=2.55, tailing_factor=1.16, theoretical_plates=7700,
         peak_purity_pass=True, mass_balance_pct=97.5),
    dict(sample_type="Stressed_Photolytic", sample_id="SP-1",
         analyte_peak_area=round(ref_area * 0.961), interfering_peak_area=12000,
         resolution=2.62, tailing_factor=1.17, theoretical_plates=7720,
         peak_purity_pass=True, mass_balance_pct=98.0),
]
pd.DataFrame(spec_rows).to_csv(OUT / "specificity.csv", index=False)

# ---- robustness: variation of chromatographic parameters around nominal
rob_rows = [
    ("pH", "Nominal", "3.0", 1, 100.0, 3.40, 1.18, 7800, 0.42),
    ("pH", "Low", "2.9", 1, 99.7, 3.10, 1.21, 7650, 0.55),
    ("pH", "High", "3.1", 1, 100.2, 3.28, 1.15, 7900, 0.48),
    ("Organic_pct", "Nominal", "30", 1, 100.0, 3.40, 1.18, 7800, 0.42),
    ("Organic_pct", "Low", "29", 1, 99.6, 2.95, 1.20, 7500, 0.61),
    ("Organic_pct", "High", "31", 1, 100.3, 3.55, 1.16, 8050, 0.49),
    ("Flow_mL_min", "Nominal", "1.00", 1, 100.0, 3.40, 1.18, 7800, 0.42),
    ("Flow_mL_min", "Low", "0.95", 1, 99.8, 3.62, 1.19, 7200, 0.52),
    ("Flow_mL_min", "High", "1.05", 1, 100.1, 3.18, 1.17, 8350, 0.47),
    ("Column_Temp_C", "Nominal", "30", 1, 100.0, 3.40, 1.18, 7800, 0.42),
    ("Column_Temp_C", "Low", "29", 1, 99.9, 3.42, 1.20, 7850, 0.46),
    ("Column_Temp_C", "High", "31", 1, 100.1, 3.36, 1.16, 7720, 0.50),
    ("Wavelength_nm", "Nominal", "254", 1, 100.0, 3.40, 1.18, 7800, 0.42),
    ("Wavelength_nm", "Low", "253", 1, 99.9, 3.39, 1.18, 7790, 0.45),
    ("Wavelength_nm", "High", "255", 1, 100.1, 3.41, 1.18, 7810, 0.44),
]
rob_cols = ["parameter", "level", "setting", "replicate", "assay_pct",
            "resolution", "tailing_factor", "theoretical_plates", "area_rsd_pct"]
pd.DataFrame(rob_rows, columns=rob_cols).to_csv(OUT / "robustness.csv", index=False)

# ---- solution stability: autosampler and bench-top over time
stab_rows = []
for cond, times, drift in (
    ("Autosampler", [0, 4, 8, 12, 24, 48], 0.033),
    ("Bench", [0, 4, 8, 24], 0.085),
):
    for t in times:
        pct = 100.0 - drift * t + rng.normal(0, 0.08)
        area = round(area_for(NOMINAL * pct / 100.0))
        stab_rows.append(dict(
            condition=cond,
            sample_type="Standard",
            time_h=t,
            replicate=1,
            response_area=area,
            measured_pct_initial=round(pct, 2),
        ))
pd.DataFrame(stab_rows).to_csv(OUT / "solution_stability.csv", index=False)

# ---- acceptance criteria (typical example values: set YOUR OWN from the SOP or protocol)
crit = [
    ("linearity_r_min", 0.999, "Correlation coefficient r, at least"),
    ("intercept_pct_max", 2.0, "Y-intercept as % of the response at 100 %, at most"),
    ("cal_bias_max_pct", 15.0, "Standard back-calculated concentration bias (%), at most"),
    ("llq_bias_max_pct", 20.0, "Lowest calibration level (LLOQ) bias (%), at most"),
    ("recovery_min", 98.0, "Mean recovery at each level (%), at least"),
    ("recovery_max", 102.0, "Mean recovery at each level (%), at most"),
    ("repeatability_rsd_max", 2.0, "Repeatability %RSD, at most"),
    ("intermediate_rsd_max", 2.0, "Intermediate precision %RSD (all 12), at most"),
    ("mean_difference_max", 2.0, "Difference between the two precision means (%), at most"),
    ("ss_area_rsd_max", 2.0, "System suitability: peak area %RSD, at most"),
    ("ss_rt_rsd_max", 1.0, "System suitability: retention time %RSD, at most"),
    ("ss_tailing_max", 2.0, "System suitability: tailing factor, at most"),
    ("ss_plates_min", 2000, "System suitability: theoretical plates, at least"),
    ("ss_resolution_min", 2.0, "System suitability: resolution, at least"),
    ("spec_interference_max", 0.5, "Specificity: blank/placebo interference (% of reference area), at most"),
    ("spec_resolution_min", 1.5, "Specificity: resolution of critical/stressed peaks, at least"),
    ("spec_mass_balance_min", 90.0, "Specificity: forced-degradation mass balance (%), at least"),
    ("spec_mass_balance_max", 110.0, "Specificity: forced-degradation mass balance (%), at most"),
    ("robustness_assay_diff_max", 2.0, "Robustness: assay difference from nominal (%), at most"),
    ("robustness_resolution_min", 1.5, "Robustness: worst-case resolution, at least"),
    ("robustness_tailing_max", 2.0, "Robustness: worst-case tailing factor, at most"),
    ("stability_recovery_min", 95.0, "Solution stability: minimum recovery vs initial (%), at least"),
    ("stability_recovery_max", 105.0, "Solution stability: maximum recovery vs initial (%), at most"),
    ("stability_max_trend_pct_per_h", 0.15, "Solution stability: max absolute trend (%/h), at most"),
]
pd.DataFrame(crit, columns=["key", "value", "description"]).to_csv(OUT / "criteria.csv", index=False)

# ---- demo CDS export (Waters Empower-style peak table) for importer testing
cds_rows = [
    dict(**{"Sample Name": "STD_50_1", "Vial": 1, "Injection Date": "2026-01-10 09:00",
            "Name": "Compound X", "RT": 4.61, "Area": 1075135, "Height": 185200,
            "USP Resolution": 3.42, "USP Tailing": 1.16, "USP Plate Count": 7820,
            "Amount": 50.0}),
    dict(**{"Sample Name": "STD_100_1", "Vial": 2, "Injection Date": "2026-01-10 09:12",
            "Name": "Compound X", "RT": 4.62, "Area": 2149298, "Height": 370100,
            "USP Resolution": 3.40, "USP Tailing": 1.18, "USP Plate Count": 7805,
            "Amount": 100.0}),
    dict(**{"Sample Name": "STD_150_1", "Vial": 3, "Injection Date": "2026-01-10 09:24",
            "Name": "Compound X", "RT": 4.63, "Area": 3224859, "Height": 555400,
            "USP Resolution": 3.39, "USP Tailing": 1.19, "USP Plate Count": 7780,
            "Amount": 150.0}),
]
pd.DataFrame(cds_rows).to_csv(OUT / "empower_export_demo.csv", index=False)

print("Simulated data written to", OUT)