"""Matplotlib chart generation for the PDF report."""
from __future__ import annotations
import matplotlib
matplotlib.use("Agg")  # headless backend, safe for servers/Kaggle
import matplotlib.pyplot as plt
import numpy as np
import tempfile
from pathlib import Path


def _setup():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


def linearity_chart(results: dict, path: Path) -> Path:
    _setup()
    lin = results["linearity"]
    cal = lin["calibration_levels"]
    x = cal["Concentration"].values.astype(float)
    y = cal["Response"].values.astype(float)
    slope, intercept = lin["slope"], lin["intercept"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    x_fit = np.linspace(x.min(), x.max(), 200)
    ax1.scatter(x, y, s=70, color="#1F4E78", zorder=3, label="Standards")
    ax1.plot(x_fit, slope * x_fit + intercept, color="#C00000",
             linewidth=1.6, label="Linear fit")
    ax1.set_xlabel("Concentration")
    ax1.set_ylabel("Response")
    ax1.set_title("Calibration Curve", fontweight="bold")
    ax1.legend(loc="upper left", frameon=True)
    ax1.text(0.62, 0.08,
             f"y = {slope:.4g}x + {intercept:.4g}\nR² = {lin['r2']:.4f}",
             transform=ax1.transAxes, fontsize=9,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                       edgecolor="#B0B0B0", alpha=0.9))

    residuals = np.asarray(lin["residuals"])
    ax2.axhline(0, color="#666666", linewidth=1.0)
    ax2.scatter(x, residuals, s=70, color="#1F4E78", zorder=3)
    ax2.set_xlabel("Concentration")
    ax2.set_ylabel("Residual")
    ax2.set_title("Residual Plot", fontweight="bold")

    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def accuracy_chart(results: dict, path: Path) -> Path:
    _setup()
    acc = results["accuracy"]["table"]
    crit = results["criteria"]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    levels = acc["Level"].astype(str).values
    recov = acc["Recovery_%"].values
    colors_bar = ["#2E7D32" if crit.recovery_low <= r <= crit.recovery_high
                  else "#C62828" for r in recov]
    bars = ax.bar(levels, recov, color=colors_bar, edgecolor="#333333",
                  linewidth=0.7, width=0.55)

    ax.axhline(crit.recovery_low, color="#C00000", linestyle="--",
               linewidth=1.2, label=f"Lower limit ({crit.recovery_low}%)")
    ax.axhline(crit.recovery_high, color="#C00000", linestyle="--",
               linewidth=1.2, label=f"Upper limit ({crit.recovery_high}%)")
    ax.axhline(100, color="#666666", linestyle=":", linewidth=1, label="100%")

    for bar, val in zip(bars, recov):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5,
                f"{val:.1f}%", ha="center", va="bottom",
                fontsize=9, fontweight="bold")

    ax.set_ylabel("Recovery (%)")
    ax.set_xlabel("Concentration level")
    ax.set_title("Accuracy: % Recovery by Level", fontweight="bold")
    ax.legend(loc="upper right", fontsize=8, frameon=True)
    ax.set_ylim(min(min(recov), crit.recovery_low) - 5,
                max(max(recov), crit.recovery_high) + 5)

    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def precision_chart(results: dict, path: Path) -> Path:
    _setup()
    prec = results["precision"]
    crit = results["criteria"]

    labels, values, limits = [], [], []
    labels.append("Repeatability RSD")
    values.append(prec["repeatability_rsd"])
    limits.append(crit.rsd_max_repeatability)
    if not np.isnan(prec.get("intermediate_rsd", np.nan)):
        labels.append("Intermediate RSD")
        values.append(prec["intermediate_rsd"])
        limits.append(crit.rsd_max_intermediate)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    colors_bar = ["#2E7D32" if v <= l else "#C62828"
                  for v, l in zip(values, limits)]
    bars = ax.bar(labels, values, color=colors_bar, edgecolor="#333333",
                  linewidth=0.7, width=0.5)

    for i, (limit, val) in enumerate(zip(limits, values)):
        ax.hlines(limit, i - 0.35, i + 0.35, colors="#C00000",
                  linestyles="--", linewidth=1.2)
        ax.text(i + 0.37, limit, f"Limit: {limit}%", va="center", fontsize=8)

    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.15,
                f"{val:.2f}%", ha="center", va="bottom",
                fontsize=10, fontweight="bold")

    ax.set_ylabel("RSD (%)")
    ax.set_title("Precision: Repeatability and Intermediate Precision",
                 fontweight="bold")
    ax.set_ylim(0, max(values + limits) * 1.3)

    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def lod_loq_chart(results: dict, path: Path) -> Path:
    _setup()
    lin = results["linearity"]
    lodloq = results["lod_loq"]
    cal = lin["calibration_levels"]

    x = cal["Concentration"].values.astype(float)
    y = cal["Response"].values.astype(float)
    slope, intercept = lin["slope"], lin["intercept"]
    lod, loq = lodloq["LOD"], lodloq["LOQ"]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    x_fit = np.linspace(0, max(x.max(), loq * 1.5), 200)
    ax.plot(x_fit, slope * x_fit + intercept, color="#C00000",
            linewidth=1.5, label="Calibration line")
    ax.scatter(x, y, s=70, color="#1F4E78", zorder=3, label="Standards")

    ax.axvline(lod, color="#F57C00", linestyle="--", linewidth=1.2,
               label=f"LOD = {lod:.3g}")
    ax.axvline(loq, color="#6A1B9A", linestyle="--", linewidth=1.2,
               label=f"LOQ = {loq:.3g}")
    ax.scatter([lod, loq],
               [slope * lod + intercept, slope * loq + intercept],
               s=120, marker="D", color=["#F57C00", "#6A1B9A"], zorder=4)

    ax.set_xlabel("Concentration")
    ax.set_ylabel("Response")
    ax.set_title("LOD and LOQ on the Calibration Curve", fontweight="bold")
    ax.legend(loc="lower right", fontsize=8, frameon=True)

    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def generate_all_charts(results: dict, output_dir: str | None = None) -> dict:
    if output_dir is None:
        output_dir = tempfile.mkdtemp(prefix="amv_charts_")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    return {
        "linearity": linearity_chart(results, out / "linearity.png"),
        "accuracy": accuracy_chart(results, out / "accuracy.png"),
        "precision": precision_chart(results, out / "precision.png"),
        "lod_loq": lod_loq_chart(results, out / "lod_loq.png"),
    }