"""PDF report generation with embedded matplotlib charts."""
from __future__ import annotations
import os
from datetime import datetime
from pathlib import Path

import numpy as np
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from .charts import generate_all_charts


NAVY = colors.HexColor("#1F4E78")
GREEN = colors.HexColor("#2E7D32")
RED = colors.HexColor("#C62828")
GREY = colors.HexColor("#B0B0B0")
LIGHT = colors.HexColor("#F2F6FC")


def _page_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(2 * cm, 1 * cm,
                      "AMV Toolkit — Developed by Dr. Najeeb Akhter")
    canvas.drawRightString(A4[0] - 2 * cm, 1 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _table_style(header=True):
    s = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1),
         [colors.white, LIGHT]),
    ]
    if header:
        s += [
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    return TableStyle(s)


def _fmt(v, g=4):
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return "N/A"
        return f"{v:.{g}g}" if abs(v) < 0.01 or abs(v) >= 1000 \
            else f"{v:.{g}f}"
    return str(v)


def build_pdf_report(results: dict, output_path: str) -> str:
    charts = generate_all_charts(results)

    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title="Analytical Method Validation Report",
        author="Dr. Najeeb Akhter",
    )

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"],
                        fontSize=18, textColor=NAVY, spaceAfter=10)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"],
                        fontSize=13, textColor=NAVY,
                        spaceBefore=14, spaceAfter=8)
    body = ParagraphStyle("Body", parent=styles["Normal"],
                          fontSize=10, leading=14, spaceAfter=6,
                          alignment=4)
    small = ParagraphStyle("Small", parent=styles["Normal"],
                           fontSize=8,
                           textColor=colors.HexColor("#555555"))

    story = []
    crit = results["criteria"]

    # ---------- Title page ----------
    story.append(Spacer(1, 3 * cm))
    story.append(Paragraph("Analytical Method Validation Report", h1))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph(
        "Linearity · LOD/LOQ · Accuracy · Precision<br/>"
        "Method validation performed according to ICH Q2(R1) guidelines.",
        body))
    story.append(Spacer(1, 1 * cm))

    overall = "PASS" if all(results["pass"].values()) else "REVIEW REQUIRED"
    meta = [
        ["Generated", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ["Software", "AMV Toolkit v0.1 (Dr. Najeeb Akhter)"],
        ["Framework", "ICH Q2(R1)"],
        ["Overall result", overall],
    ]
    t = Table(meta, colWidths=[4 * cm, 8 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF7")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, GREY),
    ]))
    story.append(t)
    story.append(PageBreak())

    # ---------- Executive summary ----------
    story.append(Paragraph("1. Executive Summary", h2))
    summary_rows = [
        ["Characteristic", "Value", "Acceptance", "Result"],
        ["Linearity (R²)", f"{results['linearity']['r2']:.4f}",
         f"≥ {crit.r2_min}",
         "PASS" if results["pass"]["linearity"] else "FAIL"],
        ["LOD", f"{results['lod_loq']['LOD']:.4g}", "3.3σ/S", "—"],
        ["LOQ", f"{results['lod_loq']['LOQ']:.4g}", "10σ/S", "—"],
        ["Mean recovery (%)", f"{results['accuracy']['mean_recovery']:.2f}",
         f"{crit.recovery_low}–{crit.recovery_high}%",
         "PASS" if results["pass"]["accuracy"] else "FAIL"],
        ["Repeatability RSD (%)",
         f"{results['precision']['repeatability_rsd']:.2f}",
         f"≤ {crit.rsd_max_repeatability}%",
         "PASS" if results["pass"]["precision"] else "FAIL"],
    ]
    if not np.isnan(results["precision"].get("intermediate_rsd", np.nan)):
        summary_rows.append([
            "Intermediate RSD (%)",
            f"{results['precision']['intermediate_rsd']:.2f}",
            f"≤ {crit.rsd_max_intermediate}%",
            "PASS" if results["precision"]["intermediate_rsd"] <=
            crit.rsd_max_intermediate else "FAIL"])

    t = Table(summary_rows,
              colWidths=[5 * cm, 3.5 * cm, 3.5 * cm, 2.5 * cm])
    st = _table_style()
    st.add("ALIGN", (1, 0), (-1, -1), "CENTER")
    for i, row in enumerate(summary_rows[1:], start=1):
        if row[3] == "PASS":
            st.add("TEXTCOLOR", (3, i), (3, i), GREEN)
            st.add("FONTNAME", (3, i), (3, i), "Helvetica-Bold")
        elif row[3] == "FAIL":
            st.add("TEXTCOLOR", (3, i), (3, i), RED)
            st.add("FONTNAME", (3, i), (3, i), "Helvetica-Bold")
    t.setStyle(st)
    story.append(t)
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(
        "All calculations follow ICH Q2(R1) recommendations: ordinary least "
        "squares regression for linearity, 3.3σ/S and 10σ/S for LOD/LOQ, "
        "percent recovery for accuracy, and relative standard deviation for "
        "precision.", body))

    # ---------- Linearity ----------
    story.append(PageBreak())
    story.append(Paragraph("2. Linearity", h2))
    story.append(Paragraph(
        "Linearity was assessed by linear regression of detector response on "
        "concentration across the calibration range. The coefficient of "
        "determination (R²) and the residual standard deviation (σ) were used "
        "to judge acceptability and to derive the detection limits.", body))
    lin = results["linearity"]
    lin_params = [
        ["Parameter", "Value"],
        ["Slope", f"{lin['slope']:.6g}"],
        ["Intercept", f"{lin['intercept']:.6g}"],
        ["r", f"{lin['r']:.5f}"],
        ["R²", f"{lin['r2']:.5f}"],
        ["Residual SD (σ, s_yx)", f"{lin['s_yx']:.6g}"],
        ["Number of calibration points", f"{lin['n_points']}"],
    ]
    t = Table(lin_params, colWidths=[6 * cm, 6 * cm])
    t.setStyle(_table_style())
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Image(str(charts["linearity"]), width=16 * cm,
                       height=6.2 * cm))

    # ---------- LOD/LOQ ----------
    story.append(Paragraph("3. Detection and Quantitation Limits", h2))
    story.append(Paragraph(
        "LOD and LOQ were derived from the calibration curve using the "
        "3.3σ/S and 10σ/S criteria of ICH Q2(R1), where S is the slope of the "
        "calibration curve and σ is the residual standard deviation.", body))
    lodloq = results["lod_loq"]
    lod_params = [
        ["Parameter", "Value"],
        ["σ (residual SD)", f"{lodloq['sigma']:.6g}"],
        ["S (slope)", f"{lodloq['slope']:.6g}"],
        ["LOD (3.3σ/S)", f"{lodloq['LOD']:.6g}"],
        ["LOQ (10σ/S)", f"{lodloq['LOQ']:.6g}"],
    ]
    t = Table(lod_params, colWidths=[6 * cm, 6 * cm])
    t.setStyle(_table_style())
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Image(str(charts["lod_loq"]), width=15 * cm,
                       height=8.4 * cm))

    # ---------- Accuracy ----------
    story.append(PageBreak())
    story.append(Paragraph("4. Accuracy (% Recovery)", h2))
    story.append(Paragraph(
        "Accuracy was assessed by spiking known amounts of analyte and "
        "comparing the measured concentration to the nominal value. "
        "Acceptable mean recovery is defined by the acceptance criteria.", body))
    acc_df = results["accuracy"]["table"]
    acc_data = [["Level", "Nominal", "n", "Mean", "SD",
                 "Recovery (%)", "RSD (%)"]]
    for _, r in acc_df.iterrows():
        acc_data.append([
            str(r["Level"]),
            f"{r['Nominal']:.4g}",
            f"{int(r['n'])}",
            f"{r['Mean_Measured']:.4g}",
            f"{r['SD']:.4g}",
            f"{r['Recovery_%']:.2f}",
            f"{r['RSD_%']:.2f}",
        ])
    t = Table(acc_data, colWidths=[2.5 * cm, 2.2 * cm, 1.0 * cm, 2.2 * cm,
                                   2.2 * cm, 2.8 * cm, 2.1 * cm])
    st = _table_style()
    st.add("ALIGN", (1, 0), (-1, -1), "CENTER")
    t.setStyle(st)
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Image(str(charts["accuracy"]), width=14 * cm,
                       height=7.9 * cm))

    # ---------- Precision ----------
    story.append(PageBreak())
    story.append(Paragraph("5. Precision", h2))
    story.append(Paragraph(
        "Precision was assessed as the relative standard deviation (%RSD) of "
        "replicate measurements. Repeatability (within-run) and intermediate "
        "precision (between-run, where applicable) are both reported.", body))
    prec = results["precision"]
    prec_data = [
        ["Parameter", "Value"],
        ["Overall mean", f"{prec['overall_mean']:.6g}"],
        ["Overall SD", f"{prec['overall_sd']:.6g}"],
        ["Repeatability SD", f"{prec['repeatability_sd']:.6g}"],
        ["Repeatability RSD (%)", f"{prec['repeatability_rsd']:.3f}"],
    ]
    if not np.isnan(prec.get("intermediate_rsd", np.nan)):
        prec_data.append(["Intermediate SD",
                          f"{prec['intermediate_sd']:.6g}"])
        prec_data.append(["Intermediate RSD (%)",
                          f"{prec['intermediate_rsd']:.3f}"])
    if "ci_low" in prec and not np.isnan(prec.get("ci_low", np.nan)):
        prec_data.append(["95% CI (mean)",
                          f"{prec['ci_low']:.4g} – {prec['ci_high']:.4g}"])
    t = Table(prec_data, colWidths=[6 * cm, 6 * cm])
    t.setStyle(_table_style())
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Image(str(charts["precision"]), width=14 * cm,
                       height=7.9 * cm))

    # ---------- Conclusion ----------
    story.append(Paragraph("6. Conclusion", h2))
    if all(results["pass"].values()):
        conclusion = (
            "All analytical validation parameters — linearity, accuracy and "
            "precision — meet the predefined acceptance criteria. The method "
            "is suitable for its intended purpose within the validated range. "
            "Detection and quantitation limits have been established as "
            "reported above."
        )
    else:
        failed = [k for k, v in results["pass"].items() if not v]
        conclusion = (
            f"The following validation parameters did not meet the acceptance "
            f"criteria and require review: {', '.join(failed)}. The method "
            "may require optimization before routine use."
        )
    story.append(Paragraph(conclusion, body))
    story.append(Spacer(1, 0.6 * cm))
    story.append(Paragraph(
        "— End of report —",
        ParagraphStyle("End", parent=small, alignment=TA_CENTER)))

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)

    # Cleanup temporary chart PNGs
    for p in charts.values():
        try:
            os.unlink(p)
        except OSError:
            pass

    return str(output_path)