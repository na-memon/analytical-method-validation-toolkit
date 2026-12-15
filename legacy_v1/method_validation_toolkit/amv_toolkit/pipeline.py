"""End-to-end validation pipeline: read Excel → compute → write Excel + PDF."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

from .config import DEFAULT_CRITERIA, AcceptanceCriteria
from .linearity import linearity_summary
from .detection_limits import lod_loq_from_calibration
from .accuracy_precision import (accuracy_by_level, precision_summary,
                                 confidence_interval)
from .report_builder import build_report
from .pdf_report import build_pdf_report


def run_validation(input_path: str | Path,
                   output_path: str | Path = "validation_report.xlsx",
                   pdf_output_path: str | Path | None = None,
                   criteria: AcceptanceCriteria | None = None) -> dict:
    """
    Read the input Excel workbook, run all validation calculations, and write
    both an Excel report (with native charts) and a PDF report.

    Expected sheets in input: Calibration, Accuracy, Precision.
    """
    criteria = criteria or DEFAULT_CRITERIA
    input_path = Path(input_path)
    output_path = Path(output_path)
    if pdf_output_path is None:
        pdf_output_path = output_path.with_suffix(".pdf")
    else:
        pdf_output_path = Path(pdf_output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_output_path.parent.mkdir(parents=True, exist_ok=True)

    cal_df = pd.read_excel(input_path, sheet_name="Calibration")
    acc_df = pd.read_excel(input_path, sheet_name="Accuracy")
    prec_df = pd.read_excel(input_path, sheet_name="Precision")

    # Linearity + LOD/LOQ
    lin = linearity_summary(cal_df)
    lodloq = lod_loq_from_calibration(lin["slope"], lin["s_yx"])

    # Accuracy
    acc_table = accuracy_by_level(acc_df)
    mean_recovery = acc_table["Recovery_%"].mean()
    acc_pass = (criteria.recovery_low <= mean_recovery <= criteria.recovery_high)

    # Precision
    group_cols = [c for c in ["Run", "Day", "Analyst"] if c in prec_df.columns]
    prec = precision_summary(prec_df, group_cols=group_cols or None)
    ci_low, ci_high = confidence_interval(
        prec["overall_mean"], prec["overall_sd"], len(prec_df),
        criteria.ci_level)
    prec["ci_low"], prec["ci_high"] = ci_low, ci_high
    prec_pass = (prec["repeatability_rsd"] <= criteria.rsd_max_repeatability and
                 (np.isnan(prec["intermediate_rsd"]) or
                  prec["intermediate_rsd"] <= criteria.rsd_max_intermediate))

    results = {
        "criteria": criteria,
        "linearity": lin,
        "lod_loq": lodloq,
        "accuracy": {"table": acc_table, "mean_recovery": mean_recovery},
        "precision": prec,
        "pass": {
            "linearity": lin["r2"] >= criteria.r2_min,
            "accuracy": bool(acc_pass),
            "precision": bool(prec_pass),
        },
    }

    # Write both report files
    build_report(results, str(output_path))
    build_pdf_report(results, str(pdf_output_path))

    results["paths"] = {
        "excel": str(output_path),
        "pdf": str(pdf_output_path),
    }
    return results