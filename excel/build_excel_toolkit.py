"""Builds Method_Validation_Toolkit.xlsx: an Excel workbook with LIVE formulas.

The workbook is filled with the simulated sample data. Replace the yellow input cells with
your own results and every calculation, the PASS/FAIL summary and the charts update.

Developed by Dr. Najeeb Akhter (v2.0).
Run:  python excel/build_excel_toolkit.py
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference, ScatterChart, Series
from openpyxl.chart.trendline import Trendline
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

AUTHOR = "Dr. Najeeb Akhter"
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent / "Method_Validation_Toolkit.xlsx"

GREEN, DARK = "1DBF73", "0E3B2E"
HEAD = PatternFill("solid", fgColor=GREEN)
INPUT = PatternFill("solid", fgColor="FFF4CC")
RESULT = PatternFill("solid", fgColor="EAF8F1")
thin = Side(style="thin", color="D1D5DB")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)

lin = pd.read_csv(DATA / "linearity.csv")
acc = pd.read_csv(DATA / "accuracy.csv")
prec = pd.read_csv(DATA / "precision.csv")
ss = pd.read_csv(DATA / "system_suitability.csv")
crit = pd.read_csv(DATA / "criteria.csv")
spec = pd.read_csv(DATA / "specificity.csv") if (DATA / "specificity.csv").exists() else None
rob = pd.read_csv(DATA / "robustness.csv") if (DATA / "robustness.csv").exists() else None
stab = pd.read_csv(DATA / "solution_stability.csv") if (DATA / "solution_stability.csv").exists() else None

wb = Workbook()


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = Font(size=18, bold=True, color=DARK)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = Font(color="6B7280")
    ws.sheet_view.showGridLines = False


def header(ws, row, col, labels):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=lab)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BOX


def put(ws, ref, value, fmt=None, fill=None, bold=False):
    c = ws[ref]
    c.value = value
    c.border = BOX
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if bold:
        c.font = Font(bold=True)
    return c


def widths(ws, ws_widths):
    for col, w in ws_widths.items():
        ws.column_dimensions[col].width = w


# ------------------------------------------------------------------ Instructions
ws = wb.active
ws.title = "Instructions"
title(ws, "Analytical Method Validation Toolkit",
      f"Excel version with live formulas | Developed by {AUTHOR} | Sample data is SIMULATED.")
lines = [
    "HOW TO USE",
    "1. Yellow cells are INPUTS. Replace the simulated values with your own results.",
    "2. Green-shaded cells are formulas. Do not type over them.",
    "3. Set your own acceptance limits in the sheet 'Criteria' (values shown are typical examples).",
    "4. Read the PASS / FAIL table in 'Summary'. Charts are in Linearity, Specificity, Robustness, SolutionStability.",
    "",
    "LAYOUT OF THE SAMPLE DESIGN",
    "Linearity: 5 levels x 3 injections.   Accuracy: 3 levels x 3 preparations.",
    "Precision: 6 preparations day 1 and 6 day 2.   System suitability: 6 injections.",
    "Specificity: blank, placebo, reference and 5 forced-degradation samples.",
    "Robustness: 5 chromatographic parameters at nominal/low/high.",
    "Solution stability: autosampler and bench-top time points.",
    "",
    "CALCULATIONS",
    "LOD = 3.3 x sigma / slope and LOQ = 10 x sigma / slope (sigma = residual SD of calibration line).",
    "Found concentration = (peak area - intercept) / slope. Recovery (%) = found / added x 100.",
    "Assay (%) = found / test concentration x 100. %RSD = SD / mean x 100.",
    "Weighted regression compares 1, 1/x, 1/x^2, 1/y, 1/y^2 using live SumProduct formulas.",
    "",
    "IMPORTANT",
    "Acceptance criteria come from your SOP, protocol or applicable guideline. This workbook does not certify a method.",
]
for i, t in enumerate(lines, 4):
    ws.cell(row=i, column=1, value=t)
    if t in ("HOW TO USE", "LAYOUT OF THE SAMPLE DESIGN", "CALCULATIONS", "IMPORTANT"):
        ws.cell(row=i, column=1).font = Font(bold=True, color=DARK, size=12)
ws.column_dimensions["A"].width = 125

# ------------------------------------------------------------------ Criteria
wc = wb.create_sheet("Criteria")
title(wc, "Acceptance criteria",
      "Yellow cells are editable. Typical example values: replace with limits from your SOP.")
header(wc, 4, 1, ["Key", "Value", "Description"])
CR = {}
for i, r in enumerate(crit.itertuples(), 5):
    put(wc, f"A{i}", r.key)
    put(wc, f"B{i}", float(r.value), fill=INPUT)
    put(wc, f"C{i}", r.description)
    CR[r.key] = f"Criteria!$B${i}"
widths(wc, {"A": 32, "B": 12, "C": 68})

# ------------------------------------------------------------------ System suitability
wss = wb.create_sheet("SystemSuitability")
title(wss, "System suitability", "Six replicate injections of the standard")
header(wss, 4, 1, ["Injection", "Retention time (min)", "Peak area", "Tailing factor",
                   "Theoretical plates", "Resolution"])
for i, r in enumerate(ss.itertuples(), 5):
    for col, v in zip("ABCDEF", [r.injection, r.retention_time_min, r.peak_area,
                                 r.tailing_factor, r.theoretical_plates, r.resolution]):
        put(wss, f"{col}{i}", v, fill=INPUT)
header(wss, 13, 1, ["Statistic", "Value"])
ss_stats = [
    ("Peak area %RSD", "=STDEV(C5:C10)/AVERAGE(C5:C10)*100", "0.00"),
    ("Retention time %RSD", "=STDEV(B5:B10)/AVERAGE(B5:B10)*100", "0.00"),
    ("Tailing factor (maximum)", "=MAX(D5:D10)", "0.00"),
    ("Theoretical plates (minimum)", "=MIN(E5:E10)", "0"),
    ("Resolution (minimum)", "=MIN(F5:F10)", "0.00"),
]
for i, (lab, f, fmt) in enumerate(ss_stats, 14):
    put(wss, f"A{i}", lab)
    put(wss, f"B{i}", f, fmt, RESULT, True)
widths(wss, {"A": 30, "B": 20, "C": 14, "D": 14, "E": 18, "F": 12})

# ------------------------------------------------------------------ Linearity
wl = wb.create_sheet("Linearity")
title(wl, "Linearity, range, LOD and LOQ", "5 levels x 3 injections")
header(wl, 4, 1, ["Level (%)", "Concentration (ug/mL)", "Injection", "Peak area", "Residual"])
for i, r in enumerate(lin.itertuples(), 5):
    for col, v in zip("ABCD", [r.level_pct, r.conc_ug_ml, r.injection, r.peak_area]):
        put(wl, f"{col}{i}", v, fill=INPUT)
    put(wl, f"E{i}", f"=D{i}-($H$5*B{i}+$H$6)", "0", RESULT)
X, Y = "B5:B19", "D5:D19"
header(wl, 4, 7, ["Statistic", "Value"])
lin_stats = [
    ("Slope (S)", f"=SLOPE({Y},{X})", "0.0"),
    ("Intercept", f"=INTERCEPT({Y},{X})", "0.0"),
    ("Correlation coefficient (r)", f"=CORREL({X},{Y})", "0.00000"),
    ("R-squared", f"=RSQ({Y},{X})", "0.00000"),
    ("Residual standard deviation (sigma)", f"=STEYX({Y},{X})", "0.0"),
    ("Test concentration (ug/mL)", 100, "0"),
    ("Intercept as % of 100 % response", "=H6/(H5*H10+H6)*100", "0.00"),
    ("LOD = 3.3 x sigma / S (ug/mL)", "=3.3*H9/H5", "0.00"),
    ("LOQ = 10 x sigma / S (ug/mL)", "=10*H9/H5", "0.00"),
    ("Points used", f"=COUNT({Y})", "0"),
    ("Slope 95 % CI, lower", f"=H5-TINV(0.05,H14-2)*H9/SQRT(DEVSQ({X}))", "0.0"),
    ("Slope 95 % CI, upper", f"=H5+TINV(0.05,H14-2)*H9/SQRT(DEVSQ({X}))", "0.0"),
    ("Lowest concentration tested (ug/mL)", f"=MIN({X})", "0"),
    ("Highest concentration tested (ug/mL)", f"=MAX({X})", "0"),
]
for i, (lab, f, fmt) in enumerate(lin_stats, 5):
    put(wl, f"G{i}", lab)
    put(wl, f"H{i}", f, fmt, INPUT if lab.startswith("Test conc") else RESULT, True)
widths(wl, {"A": 10, "B": 22, "C": 10, "D": 14, "E": 12, "F": 3, "G": 38, "H": 16})

sc = ScatterChart()
sc.title = "Calibration curve"
sc.style = 13
sc.x_axis.title = "Concentration (ug/mL)"
sc.y_axis.title = "Peak area"
sc.legend = None
s = Series(Reference(wl, min_col=4, min_row=5, max_row=19),
           Reference(wl, min_col=2, min_row=5, max_row=19))
s.marker.symbol = "circle"
s.marker.size = 7
s.marker.graphicalProperties.solidFill = GREEN
s.marker.graphicalProperties.line.solidFill = GREEN
s.graphicalProperties.line.noFill = True
s.trendline = Trendline(trendlineType="linear", dispRSqr=True, dispEq=True)
sc.series.append(s)
sc.height, sc.width = 8, 15
wl.add_chart(sc, "J4")

rc = ScatterChart()
rc.title = "Residuals"
rc.style = 13
rc.x_axis.title = "Concentration (ug/mL)"
rc.y_axis.title = "Residual"
rc.legend = None
r_ = Series(Reference(wl, min_col=5, min_row=5, max_row=19),
            Reference(wl, min_col=2, min_row=5, max_row=19))
r_.marker.symbol = "circle"
r_.marker.size = 7
r_.marker.graphicalProperties.solidFill = DARK
r_.graphicalProperties.line.noFill = True
rc.series.append(r_)
rc.height, rc.width = 8, 15
wl.add_chart(rc, "J22")

# ------------------------------------------------------------------ Weighted regression (live formulas)
ww = wb.create_sheet("WeightedRegression")
title(ww, "Weighted regression (WLS) comparison",
      "Live SumProduct formulas comparing 1, 1/x, 1/x^2, 1/y, 1/y^2.")
header(ww, 4, 1, ["Concentration (x)", "Peak area (y)", "w = 1", "w = 1/x",
                   "w = 1/x^2", "w = 1/y", "w = 1/y^2"])
for i, r in enumerate(lin.itertuples(), 5):
    put(ww, f"A{i}", r.conc_ug_ml, fill=INPUT)
    put(ww, f"B{i}", r.peak_area, fill=INPUT)
    put(ww, f"C{i}", 1, "0.000000", RESULT)
    put(ww, f"D{i}", f"=1/A{i}", "0.000000", RESULT)
    put(ww, f"E{i}", f"=1/(A{i}^2)", "0.000000", RESULT)
    put(ww, f"F{i}", f"=1/B{i}", "0.00000000", RESULT)
    put(ww, f"G{i}", f"=1/(B{i}^2)", "0.0000000000", RESULT)

header(ww, 4, 9, ["Weighting", "Weight Col", "WLS Slope", "WLS Intercept",
                   "Max |Bias %|", "LLOQ |Bias %|"])
weights_info = [("1", "C", "P", "Q"), ("1/x", "D", "R", "S"),
                ("1/x2", "E", "T", "U"), ("1/y", "F", "V", "W"),
                ("1/y2", "G", "X", "Y")]

for idx, (label, col_l, bc_col, bias_col) in enumerate(weights_info, start=5):
    w_rng = f"${col_l}$5:${col_l}$19"
    x_rng = "$A$5:$A$19"
    y_rng = "$B$5:$B$19"
    denom = (f"(SUMPRODUCT({w_rng})*SUMPRODUCT({w_rng},{x_rng},{x_rng})"
             f"-SUMPRODUCT({w_rng},{x_rng})^2)")
    slope_f = (f"=(SUMPRODUCT({w_rng})*SUMPRODUCT({w_rng},{x_rng},{y_rng})"
               f"-SUMPRODUCT({w_rng},{x_rng})*SUMPRODUCT({w_rng},{y_rng}))/{denom}")
    inter_f = (f"=(SUMPRODUCT({w_rng},{y_rng})"
               f"-K{idx}*SUMPRODUCT({w_rng},{x_rng}))/SUMPRODUCT({w_rng})")
    put(ww, f"I{idx}", label, bold=True)
    put(ww, f"J{idx}", col_l)
    put(ww, f"K{idx}", slope_f, "0.0", RESULT, True)
    put(ww, f"L{idx}", inter_f, "0.0", RESULT, True)

    # Helper columns for back-calculated concentration and % bias
    header(ww, 4, 16, [f"{label} back-calc", f"{label} % bias"])
    for rr in range(5, 20):
        put(ww, f"{bc_col}{rr}", f"=(B{rr}-$L${idx})/$K${idx}", "0.00", RESULT)
        put(ww, f"{bias_col}{rr}", f"=ABS(({bc_col}{rr}-A{rr})/A{rr})*100", "0.00", RESULT)

    put(ww, f"M{idx}", f"=MAX({bias_col}5:{bias_col}19)", "0.00", RESULT, True)
    put(ww, f"N{idx}",
        f"=SUMPRODUCT(MAX((A5:A19=MIN(A5:A19))*{bias_col}5:{bias_col}19))",
        "0.00", RESULT, True)

# Highlight best model (lowest max bias)
ww.conditional_formatting.add(
    "M5:M9",
    CellIsRule(operator="equal", formula=["MIN($M$5:$M$9)"],
               fill=PatternFill("solid", bgColor="C6EFCE", fgColor="C6EFCE"))
)
widths(ww, {"A": 16, "B": 14, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12,
            "I": 14, "J": 10, "K": 14, "L": 16, "M": 14, "N": 14})

# Keep only P:Q visible initially? All columns are fine, helper columns are to the right.

# ------------------------------------------------------------------ Accuracy
wa = wb.create_sheet("Accuracy")
title(wa, "Accuracy (recovery)",
      "3 levels x 3 preparations. Found concentration is read from the calibration line.")
header(wa, 4, 1, ["Level (%)", "Preparation", "Added (ug/mL)", "Peak area",
                  "Found (ug/mL)", "Recovery (%)"])
for i, r in enumerate(acc.itertuples(), 5):
    for col, v in zip("ABCD", [r.level_pct, r.replicate, r.added_ug_ml, r.peak_area]):
        put(wa, f"{col}{i}", v, fill=INPUT)
    put(wa, f"E{i}", f"=(D{i}-Linearity!$H$6)/Linearity!$H$5", "0.00", RESULT)
    put(wa, f"F{i}", f"=E{i}/C{i}*100", "0.0", RESULT)
header(wa, 4, 8, ["Level", "n", "Mean recovery (%)", "SD", "%RSD"])
for k, (lvl, r0, r1) in enumerate([(80, 5, 7), (100, 8, 10), (120, 11, 13)], 5):
    put(wa, f"H{k}", f"{lvl} %")
    put(wa, f"I{k}", f"=COUNT(F{r0}:F{r1})", "0", RESULT)
    put(wa, f"J{k}", f"=AVERAGE(F{r0}:F{r1})", "0.0", RESULT, True)
    put(wa, f"K{k}", f"=STDEV(F{r0}:F{r1})", "0.00", RESULT)
    put(wa, f"L{k}", f"=K{k}/J{k}*100", "0.00", RESULT)
put(wa, "H8", "All levels")
put(wa, "I8", "=COUNT(F5:F13)", "0", RESULT)
put(wa, "J8", "=AVERAGE(F5:F13)", "0.0", RESULT, True)
put(wa, "K8", "=STDEV(F5:F13)", "0.00", RESULT)
put(wa, "L8", "=K8/J8*100", "0.00", RESULT)
put(wa, "H10", "95 % CI of mean recovery, lower")
put(wa, "J10", "=J8-TINV(0.05,I8-1)*K8/SQRT(I8)", "0.0", RESULT)
put(wa, "H11", "95 % CI of mean recovery, upper")
put(wa, "J11", "=J8+TINV(0.05,I8-1)*K8/SQRT(I8)", "0.0", RESULT)
widths(wa, {"A": 10, "B": 12, "C": 14, "D": 14, "E": 14, "F": 14,
            "G": 3, "H": 32, "I": 6, "J": 18, "K": 10, "L": 10})

# ------------------------------------------------------------------ Precision
wp = wb.create_sheet("Precision")
title(wp, "Precision",
      "Repeatability (day 1) and intermediate precision (day 2), six preparations each")
header(wp, 4, 1, ["Preparation", "Peak area", "Found (ug/mL)", "Assay (%)"])
header(wp, 4, 6, ["Preparation", "Peak area", "Found (ug/mL)", "Assay (%)"])
wp["A3"] = "Repeatability"
wp["F3"] = "Intermediate"
wp["A3"].font = wp["F3"].font = Font(bold=True, color=DARK)
rep = prec[prec.study == "Repeatability"].reset_index(drop=True)
inter = prec[prec.study == "Intermediate"].reset_index(drop=True)
for i in range(6):
    r = 5 + i
    put(wp, f"A{r}", int(rep.preparation[i]), fill=INPUT)
    put(wp, f"B{r}", int(rep.peak_area[i]), fill=INPUT)
    put(wp, f"C{r}", f"=(B{r}-Linearity!$H$6)/Linearity!$H$5", "0.00", RESULT)
    put(wp, f"D{r}", f"=C{r}/Linearity!$H$10*100", "0.00", RESULT)
    put(wp, f"F{r}", int(inter.preparation[i]), fill=INPUT)
    put(wp, f"G{r}", int(inter.peak_area[i]), fill=INPUT)
    put(wp, f"H{r}", f"=(G{r}-Linearity!$H$6)/Linearity!$H$5", "0.00", RESULT)
    put(wp, f"I{r}", f"=H{r}/Linearity!$H$10*100", "0.00", RESULT)
for lab, rr_, f_rep, f_int, fmt in [
    ("n", 12, "=COUNT(D5:D10)", "=COUNT(I5:I10)", "0"),
    ("Mean assay (%)", 13, "=AVERAGE(D5:D10)", "=AVERAGE(I5:I10)", "0.00"),
    ("SD", 14, "=STDEV(D5:D10)", "=STDEV(I5:I10)", "0.00"),
    ("%RSD", 15, "=D14/D13*100", "=I14/I13*100", "0.00"),
]:
    put(wp, f"A{rr_}", lab, bold=True)
    put(wp, f"D{rr_}", f_rep, fmt, RESULT, True)
    put(wp, f"F{rr_}", lab, bold=True)
    put(wp, f"I{rr_}", f_int, fmt, RESULT, True)
header(wp, 17, 1, ["All 12 preparations", "", "", "Value"])
comb = [
    ("n", "=COUNT(D5:D10,I5:I10)", "0"),
    ("Mean assay (%)", "=AVERAGE(D5:D10,I5:I10)", "0.00"),
    ("SD", "=STDEV(D5:D10,I5:I10)", "0.00"),
    ("%RSD", "=D20/D19*100", "0.00"),
    ("Difference between the two means (%)", "=ABS(D13-I13)", "0.00"),
    ("F-test p-value (variances)", "=FTEST(D5:D10,I5:I10)", "0.000"),
    ("t-test p-value (means)", "=TTEST(D5:D10,I5:I10,2,2)", "0.000"),
]
for i, (lab, f, fmt) in enumerate(comb, 18):
    put(wp, f"A{i}", lab)
    put(wp, f"D{i}", f, fmt, RESULT, True)
widths(wp, {"A": 36, "B": 12, "C": 14, "D": 12, "E": 3,
            "F": 14, "G": 12, "H": 14, "I": 12})

# ------------------------------------------------------------------ Specificity (v2)
if spec is not None:
    wsp = wb.create_sheet("Specificity")
    title(wsp, "Specificity",
          "Blank/placebo interference, resolution, peak purity and forced-degradation mass balance.")
    header(wsp, 4, 1, ["Sample Type", "Sample ID", "Analyte area", "Interfering area",
                       "Resolution", "Tailing", "Plates", "Purity pass",
                       "Mass balance (%)", "Interference (%)"])
    for i, r in enumerate(spec.itertuples(), 5):
        for col, v in zip("ABCDEFGHI", [
            r.sample_type, r.sample_id, r.analyte_peak_area, r.interfering_peak_area,
            r.resolution, r.tailing_factor, r.theoretical_plates,
            bool(r.peak_purity_pass), r.mass_balance_pct
        ]):
            put(wsp, f"{col}{i}", v, fill=INPUT)
        put(wsp, f"J{i}",
            f'=IF(ISNUMBER(SEARCH("Blank",A{i})),D{i}/MAX($C$5:$C${4+len(spec)})*100,'
            f'IF(ISNUMBER(SEARCH("Placebo",A{i})),D{i}/MAX($C$5:$C${4+len(spec)})*100,""))',
            "0.00", RESULT)
    last_sp = 4 + len(spec)
    header(wsp, last_sp + 2, 1, ["Summary Metric", "Value"])
    summary_sp = [
        ("Max blank/placebo interference (%)", f"=MAX(J5:J{last_sp})", "0.00"),
        ("Minimum resolution", f"=MIN(E5:E{last_sp})", "0.00"),
        ("All peak purity pass", f'=IF(COUNTIF(H5:H{last_sp},TRUE)={len(spec)},"PASS","FAIL")', None),
        ("Mass balance minimum (%)", f"=MIN(I5:I{last_sp})", "0.0"),
        ("Mass balance maximum (%)", f"=MAX(I5:I{last_sp})", "0.0"),
    ]
    for idx, (lab, f, fmt) in enumerate(summary_sp, start=last_sp + 3):
        put(wsp, f"A{idx}", lab)
        put(wsp, f"B{idx}", f, fmt, RESULT, True)

    ch_sp = BarChart()
    ch_sp.type = "col"
    ch_sp.title = "Forced-degradation mass balance (%)"
    ch_sp.y_axis.title = "Mass balance (%)"
    ch_sp.width, ch_sp.height = 15, 8
    data_sp = Reference(wsp, min_col=9, min_row=4, max_row=last_sp)
    cats_sp = Reference(wsp, min_col=1, min_row=5, max_row=last_sp)
    ch_sp.add_data(data_sp, titles_from_data=True)
    ch_sp.set_categories(cats_sp)
    wsp.add_chart(ch_sp, "L4")
    widths(wsp, {"A": 20, "B": 14, "C": 14, "D": 16, "E": 12, "F": 10,
                 "G": 10, "H": 12, "I": 16, "J": 16})

# ------------------------------------------------------------------ Robustness (v2)
if rob is not None:
    wrb = wb.create_sheet("Robustness")
    title(wrb, "Robustness",
          "Small deliberate changes in chromatographic parameters around nominal conditions.")
    header(wrb, 4, 1, ["Parameter", "Level", "Setting", "Replicate", "Assay (%)",
                       "Resolution", "Tailing", "Plates", "Area RSD (%)",
                       "|ΔAssay vs nominal| (%)"])
    for i, r in enumerate(rob.itertuples(), 5):
        for col, v in zip("ABCDEFGHI", [
            r.parameter, r.level, r.setting, r.replicate, r.assay_pct,
            r.resolution, r.tailing_factor, r.theoretical_plates, r.area_rsd_pct
        ]):
            put(wrb, f"{col}{i}", v, fill=INPUT)
        put(wrb, f"J{i}", f'=ABS(E{i}-AVERAGEIF($B$5:$B${4+len(rob)},"Nominal",$E$5:$E${4+len(rob)}))',
            "0.00", RESULT)
    last_rb = 4 + len(rob)
    header(wrb, last_rb + 2, 1, ["Summary Metric", "Value"])
    summary_rb = [
        ("Max |ΔAssay vs nominal| (%)", f"=MAX(J5:J{last_rb})", "0.00"),
        ("Worst-case resolution", f"=MIN(F5:F{last_rb})", "0.00"),
        ("Worst-case tailing", f"=MAX(G5:G{last_rb})", "0.00"),
        ("Worst-case plates", f"=MIN(H5:H{last_rb})", "0"),
    ]
    for idx, (lab, f, fmt) in enumerate(summary_rb, start=last_rb + 3):
        put(wrb, f"A{idx}", lab)
        put(wrb, f"B{idx}", f, fmt, RESULT, True)

    ch_rb = BarChart()
    ch_rb.type = "col"
    ch_rb.title = "Max assay difference by parameter"
    ch_rb.y_axis.title = "Max |ΔAssay| (%)"
    ch_rb.width, ch_rb.height = 15, 8
    data_rb = Reference(wrb, min_col=10, min_row=4, max_row=last_rb)
    cats_rb = Reference(wrb, min_col=1, min_row=5, max_row=last_rb)
    ch_rb.add_data(data_rb, titles_from_data=True)
    ch_rb.set_categories(cats_rb)
    wrb.add_chart(ch_rb, "L4")
    widths(wrb, {"A": 18, "B": 12, "C": 10, "D": 10, "E": 12, "F": 12,
                 "G": 10, "H": 12, "I": 14, "J": 22})

# ------------------------------------------------------------------ Solution stability (v2)
if stab is not None:
    wst = wb.create_sheet("SolutionStability")
    title(wst, "Solution stability",
          "Autosampler and bench-top recovery vs initial over time.")
    header(wst, 4, 1, ["Condition", "Sample Type", "Time (h)", "Replicate",
                       "Response area", "Reported % initial", "Live % initial"])
    for i, r in enumerate(stab.itertuples(), 5):
        for col, v in zip("ABCDEF", [
            r.condition, r.sample_type, r.time_h, r.replicate,
            r.response_area, r.measured_pct_initial
        ]):
            put(wst, f"{col}{i}", v, fill=INPUT)
        put(wst, f"G{i}",
            f"=E{i}/SUMPRODUCT(($A$5:$A${4+len(stab)}=A{i})*($C$5:$C${4+len(stab)}=0)*($E$5:$E${4+len(stab)}))*100",
            "0.00", RESULT)
    last_st = 4 + len(stab)
    header(wst, last_st + 2, 1, ["Condition", "Linear trend slope (%/h)", "Min % initial", "Max % initial"])
    conditions = list(stab["condition"].unique())
    for idx, cond in enumerate(conditions, start=last_st + 3):
        put(wst, f"A{idx}", cond, bold=True)
        # Determine the exact Excel row range for this condition
        cond_rows = stab[stab["condition"] == cond].index
        start_row = int(cond_rows[0]) + 5
        end_row = int(cond_rows[-1]) + 5

        # Use classic functions only: SLOPE, MIN, MAX (no FILTER, no MINIFS/MAXIFS)
        put(wst, f"B{idx}",
            f"=SLOPE(G{start_row}:G{end_row},C{start_row}:C{end_row})",
            "0.000", RESULT, True)
        put(wst, f"C{idx}", f"=MIN(G{start_row}:G{end_row})", "0.00", RESULT, True)
        put(wst, f"D{idx}", f"=MAX(G{start_row}:G{end_row})", "0.00", RESULT, True)

    # Chart (unchanged)
    ch_st = ScatterChart()
    ch_st.title = "Solution stability (% initial vs time)"
    ch_st.x_axis.title = "Time (h)"
    ch_st.y_axis.title = "Recovery (% initial)"
    ch_st.width, ch_st.height = 15, 8
    for cond in conditions:
        first_row = int(stab.index[stab["condition"] == cond][0]) + 5
        last_row = int(stab.index[stab["condition"] == cond][-1]) + 5
        s_st = Series(Reference(wst, min_col=7, min_row=first_row, max_row=last_row),
                      Reference(wst, min_col=3, min_row=first_row, max_row=last_row),
                      title=cond)
        s_st.marker.symbol = "circle"
        s_st.marker.size = 7
        s_st.trendline = Trendline(trendlineType="linear", dispRSqr=True, dispEq=True)
        ch_st.series.append(s_st)
    wst.add_chart(ch_st, "F6")
    widths(wst, {"A": 18, "B": 14, "C": 10, "D": 10, "E": 16, "F": 18, "G": 16})

# ------------------------------------------------------------------ Summary
wsu = wb.create_sheet("Summary", 1)
title(wsu, "Validation summary",
      f"PASS / FAIL against acceptance criteria | Developed by {AUTHOR}")
header(wsu, 4, 1, ["Group", "Parameter", "Result", "Acceptance criterion", "Status"])
C = CR
rows = [
    ("System suitability", "Peak area %RSD", "=SystemSuitability!B14", "0.00",
     f'="<= "&TEXT({C["ss_area_rsd_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["ss_area_rsd_max"]},"PASS","FAIL")'),
    ("System suitability", "Retention time %RSD", "=SystemSuitability!B15", "0.00",
     f'="<= "&TEXT({C["ss_rt_rsd_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["ss_rt_rsd_max"]},"PASS","FAIL")'),
    ("System suitability", "Tailing factor (maximum)", "=SystemSuitability!B16", "0.00",
     f'="<= "&TEXT({C["ss_tailing_max"]},"0.0")',
     f'=IF(C{{r}}<={C["ss_tailing_max"]},"PASS","FAIL")'),
    ("System suitability", "Theoretical plates (minimum)", "=SystemSuitability!B17", "0",
     f'=">= "&TEXT({C["ss_plates_min"]},"0")',
     f'=IF(C{{r}}>={C["ss_plates_min"]},"PASS","FAIL")'),
    ("System suitability", "Resolution (minimum)", "=SystemSuitability!B18", "0.00",
     f'=">= "&TEXT({C["ss_resolution_min"]},"0.0")',
     f'=IF(C{{r}}>={C["ss_resolution_min"]},"PASS","FAIL")'),
    ("Linearity", "Correlation coefficient r", "=Linearity!H7", "0.00000",
     f'=">= "&TEXT({C["linearity_r_min"]},"0.000")',
     f'=IF(C{{r}}>={C["linearity_r_min"]},"PASS","FAIL")'),
    ("Linearity", "Y-intercept as % of 100 % response", "=ABS(Linearity!H11)", "0.00",
     f'="<= "&TEXT({C["intercept_pct_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["intercept_pct_max"]},"PASS","FAIL")'),
    ("Range", "Lowest concentration tested (ug/mL)", "=Linearity!H17", "0",
     '="Reported"', '="REPORTED"'),
    ("Range", "Highest concentration tested (ug/mL)", "=Linearity!H18", "0",
     '="Reported"', '="REPORTED"'),
    ("Sensitivity", "LOD (ug/mL)", "=Linearity!H12", "0.00",
     '="Reported"', '="REPORTED"'),
    ("Sensitivity", "LOQ (ug/mL)", "=Linearity!H13", "0.00",
     '="Reported"', '="REPORTED"'),
    ("Accuracy", "Mean recovery at 80 %", "=Accuracy!J5", "0.0",
     f'=TEXT({C["recovery_min"]},"0.0")&" to "&TEXT({C["recovery_max"]},"0.0")&" %"',
     f'=IF(AND(C{{r}}>={C["recovery_min"]},C{{r}}<={C["recovery_max"]}),"PASS","FAIL")'),
    ("Accuracy", "Mean recovery at 100 %", "=Accuracy!J6", "0.0",
     f'=TEXT({C["recovery_min"]},"0.0")&" to "&TEXT({C["recovery_max"]},"0.0")&" %"',
     f'=IF(AND(C{{r}}>={C["recovery_min"]},C{{r}}<={C["recovery_max"]}),"PASS","FAIL")'),
    ("Accuracy", "Mean recovery at 120 %", "=Accuracy!J7", "0.0",
     f'=TEXT({C["recovery_min"]},"0.0")&" to "&TEXT({C["recovery_max"]},"0.0")&" %"',
     f'=IF(AND(C{{r}}>={C["recovery_min"]},C{{r}}<={C["recovery_max"]}),"PASS","FAIL")'),
    ("Precision", "Repeatability %RSD (n=6)", "=Precision!D15", "0.00",
     f'="<= "&TEXT({C["repeatability_rsd_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["repeatability_rsd_max"]},"PASS","FAIL")'),
    ("Precision", "Intermediate precision %RSD (n=12)", "=Precision!D21", "0.00",
     f'="<= "&TEXT({C["intermediate_rsd_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["intermediate_rsd_max"]},"PASS","FAIL")'),
    ("Precision", "Difference between the two means (%)", "=Precision!D22", "0.00",
     f'="<= "&TEXT({C["mean_difference_max"]},"0.0")&" %"',
     f'=IF(C{{r}}<={C["mean_difference_max"]},"PASS","FAIL")'),
]
# Add v2 rows dynamically if sheets exist
if spec is not None:
    last_sp = 4 + len(spec)
    rows += [
        ("Specificity", "Max blank/placebo interference (%)",
         f"=Specificity!B{last_sp + 3}", "0.00",
         f'="<= "&TEXT({C.get("spec_interference_max", "0.5")},"0.0")&" %"',
         f'=IF(C{{r}}<={C.get("spec_interference_max", "0.5")},"PASS","FAIL")'),
        ("Specificity", "Minimum resolution", f"=Specificity!B{last_sp + 4}", "0.00",
         f'=">= "&TEXT({C.get("spec_resolution_min", "1.5")},"0.0")',
         f'=IF(C{{r}}>={C.get("spec_resolution_min", "1.5")},"PASS","FAIL")'),
        ("Specificity", "Mass balance min (%)", f"=Specificity!B{last_sp + 6}", "0.0",
         f'=">= "&TEXT({C.get("spec_mass_balance_min", "90")},"0.0")',
         f'=IF(C{{r}}>={C.get("spec_mass_balance_min", "90")},"PASS","FAIL")'),
        ("Specificity", "Mass balance max (%)", f"=Specificity!B{last_sp + 7}", "0.0",
         f'="<= "&TEXT({C.get("spec_mass_balance_max", "110")},"0.0")',
         f'=IF(C{{r}}<={C.get("spec_mass_balance_max", "110")},"PASS","FAIL")'),
    ]
if rob is not None:
    last_rb = 4 + len(rob)
    rows += [
        ("Robustness", "Max |ΔAssay vs nominal| (%)", f"=Robustness!B{last_rb + 3}", "0.00",
         f'="<= "&TEXT({C.get("robustness_assay_diff_max", "2.0")},"0.0")&" %"',
         f'=IF(C{{r}}<={C.get("robustness_assay_diff_max", "2.0")},"PASS","FAIL")'),
        ("Robustness", "Worst-case resolution", f"=Robustness!B{last_rb + 4}", "0.00",
         f'=">= "&TEXT({C.get("robustness_resolution_min", "1.5")},"0.0")',
         f'=IF(C{{r}}>={C.get("robustness_resolution_min", "1.5")},"PASS","FAIL")'),
        ("Robustness", "Worst-case tailing", f"=Robustness!B{last_rb + 5}", "0.00",
         f'="<= "&TEXT({C.get("robustness_tailing_max", "2.0")},"0.0")',
         f'=IF(C{{r}}<={C.get("robustness_tailing_max", "2.0")},"PASS","FAIL")'),
    ]
if stab is not None:
    last_st = 4 + len(stab)
    rows += [
        ("Solution stability", "Maximum |trend slope| (%/h)", f"=MAX(ABS(SolutionStability!B{last_st + 3}:B{last_st + 2 + len(stab['condition'].unique())}))", "0.000",
         f'="<= "&TEXT({C.get("stability_max_trend_pct_per_h", "0.15")},"0.00")&" %/h"',
         f'=IF(C{{r}}<={C.get("stability_max_trend_pct_per_h", "0.15")},"PASS","FAIL")'),
    ]

for i, (g, p, f, fmt, crit_f, st_f) in enumerate(rows, 5):
    put(wsu, f"A{i}", g)
    put(wsu, f"B{i}", p)
    put(wsu, f"C{i}", f, fmt, RESULT, True)
    put(wsu, f"D{i}", crit_f)
    put(wsu, f"E{i}", st_f.replace("{r}", str(i)), bold=True)

last = 4 + len(rows)
wsu.conditional_formatting.add(
    f"E5:E{last}",
    CellIsRule(operator="equal", formula=['"PASS"'],
               fill=PatternFill("solid", bgColor="C6EFCE", fgColor="C6EFCE"))
)
wsu.conditional_formatting.add(
    f"E5:E{last}",
    CellIsRule(operator="equal", formula=['"FAIL"'],
               fill=PatternFill("solid", bgColor="FFC7CE", fgColor="FFC7CE"))
)
wsu.conditional_formatting.add(
    f"E5:E{last}",
    CellIsRule(operator="equal", formula=['"REPORTED"'],
               fill=PatternFill("solid", bgColor="E5E7EB", fgColor="E5E7EB"))
)
put(wsu, f"B{last + 2}", "Criteria passed", bold=True)
put(wsu, f"C{last + 2}", f'=COUNTIF(E5:E{last},"PASS")', "0", RESULT, True)
put(wsu, f"B{last + 3}", "Criteria failed", bold=True)
put(wsu, f"C{last + 3}", f'=COUNTIF(E5:E{last},"FAIL")', "0", RESULT, True)
put(wsu, f"B{last + 5}", "Report generated by", bold=True)
put(wsu, f"C{last + 5}", AUTHOR, bold=True)
widths(wsu, {"A": 20, "B": 42, "C": 16, "D": 26, "E": 14})

for sheet in wb.worksheets:
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True

wb.save(OUT)
print("Saved", OUT)