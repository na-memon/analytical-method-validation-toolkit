"""Automatic import adapters for HPLC/CDS exports with SHA-256 provenance.

Supported formats:
- Waters Empower peak table CSV
- Agilent ChemStation / OpenLab peak table CSV
- Shimadzu LabSolutions peak table CSV/TSV
- Generic CSV with column mapping
- ASTM AIA / ANDI .cdf raw chromatogram signal (NetCDF classic via scipy)

Usage:
    python -c "from importers import import_cds_export; df = import_cds_export('data/empower_export_demo.csv'); print(df.head())"
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

CANONICAL_COLUMNS = [
    "sample_id", "vial", "injection_time", "peak_name", "rt_min",
    "area", "height", "usp_resolution", "usp_tailing", "usp_plates",
    "amount", "source_file", "source_sha256", "software_origin",
]

VENDOR_PROFILES = {
    "empower": {
        "delimiter": ",",
        "columns": {
            "sample_id": "Sample Name",
            "vial": "Vial",
            "injection_time": "Injection Date",
            "peak_name": "Name",
            "rt_min": "RT",
            "area": "Area",
            "height": "Height",
            "usp_resolution": "USP Resolution",
            "usp_tailing": "USP Tailing",
            "usp_plates": "USP Plate Count",
            "amount": "Amount",
        },
    },
    "chemstation": {
        "delimiter": ",",
        "columns": {
            "sample_id": "Sample Name",
            "vial": "Vial",
            "injection_time": "Acq. Date-Time",
            "peak_name": "Name",
            "rt_min": "RetTime [min]",
            "area": "Area [mAU*s]",
            "height": "Height [mAU]",
            "usp_resolution": "Res [min]",
            "usp_tailing": "Sym.",
            "usp_plates": "Plates",
            "amount": "Amount",
        },
    },
    "labsolutions": {
        "delimiter": "\t",
        "columns": {
            "sample_id": "Sample Name",
            "vial": "Vial#",
            "injection_time": "Date Acquired",
            "peak_name": "Name",
            "rt_min": "Ret. Time",
            "area": "Area",
            "height": "Height",
            "usp_resolution": "Resolution(USP)",
            "usp_tailing": "Tailing Factor",
            "usp_plates": "Theoretical Plate",
            "amount": "Conc.",
        },
    },
}


def file_sha256(path: str | Path) -> str:
    """Return SHA-256 hex digest of a file for data-integrity provenance."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _normalize_col(name: str) -> str:
    return "".join(ch.lower() for ch in str(name) if ch.isalnum())


def detect_vendor(raw: pd.DataFrame) -> str:
    """Detect CDS vendor profile from column headers, or fall back to generic."""
    cols_norm = {_normalize_col(c): c for c in raw.columns}
    for vendor, cfg in VENDOR_PROFILES.items():
        mapped = cfg["columns"]
        hits = sum(
            1 for src in mapped.values() if _normalize_col(src) in cols_norm
        )
        if hits >= 4:
            return vendor
    # Heuristic detection by typical column names
    if any("rettime" in c or "acqdatetime" in c for c in cols_norm):
        return "chemstation"
    if any("ret.time" in str(c) for c in cols_norm) or "vial#" in cols_norm:
        return "labsolutions"
    if "usp plate count" in cols_norm or "sample name" in cols_norm:
        return "empower"
    return "generic"


def _generic_heuristic_map(raw: pd.DataFrame) -> dict[str, str]:
    """Best-effort automatic mapping for generic CSVs."""
    heuristics = {
        "sample_id": ("samplename", "sampleid", "sample", "name"),
        "vial": ("vial", "vial#", "vialnumber"),
        "injection_time": ("injectiondate", "acqdatetime", "dateacquired", "time", "datetime"),
        "peak_name": ("peakname", "component", "analyte", "peak"),
        "rt_min": ("rt", "rtmin", "rettime", "retentiontime"),
        "area": ("area", "peakarea", "areamaus"),
        "height": ("height", "peakheight"),
        "usp_resolution": ("uspresolution", "resolution", "resmin"),
        "usp_tailing": ("usptailing", "tailing", "sym", "tailingfactor"),
        "usp_plates": ("uspplatecount", "plates", "theoreticalplates", "theoreticalplate"),
        "amount": ("amount", "conc", "concentration", "level"),
    }
    norm_map = {_normalize_col(c): c for c in raw.columns}
    mapping = {}
    for target, candidates in heuristics.items():
        for cand in candidates:
            if cand in norm_map:
                mapping[target] = norm_map[cand]
                break
    return mapping


def import_cds_export(path: str | Path, vendor: str = "auto") -> pd.DataFrame:
    """Import a CDS peak-table export into the canonical peak-table schema."""
    path = Path(path)
    sha = file_sha256(path)

    # Detect raw AIA/ANDI .cdf chromatogram file
    if path.suffix.lower() == ".cdf":
        return import_aia_cdf(path)

    # Peek delimiter & vendor
    sample_text = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:5]
    delimiter = "\t" if any("\t" in line for line in sample_text) else ","

    if vendor == "auto":
        raw = pd.read_csv(path, delimiter=delimiter, encoding="utf-8-sig")
        vendor = detect_vendor(raw)
    else:
        cfg = VENDOR_PROFILES.get(vendor)
        if cfg:
            delimiter = cfg["delimiter"]
            raw = pd.read_csv(path, delimiter=delimiter, encoding="utf-8-sig")
        else:
            raw = pd.read_csv(path, delimiter=delimiter, encoding="utf-8-sig")

    if vendor in VENDOR_PROFILES:
        col_map = VENDOR_PROFILES[vendor]["columns"]
    else:
        col_map = _generic_heuristic_map(raw)
        vendor = "generic"

    out = pd.DataFrame(index=raw.index)
    for canonical, src in col_map.items():
        if src in raw.columns:
            out[canonical] = raw[src]
        else:
            out[canonical] = pd.NA

    for col in CANONICAL_COLUMNS:
        if col not in out.columns:
            out[col] = pd.NA

    out["source_file"] = str(path)
    out["source_sha256"] = sha
    out["software_origin"] = vendor
    return out[CANONICAL_COLUMNS]


def import_aia_cdf(path: str | Path) -> pd.DataFrame:
    """Read raw chromatogram signal from an ASTM AIA/ANDI .cdf file.

    Uses scipy.io.netcdf_file (NetCDF classic), which handles standard AIA CDFs
    without needing external native libraries.
    """
    path = Path(path)
    sha = file_sha256(path)
    with netcdf_file(str(path), "r", mmap=False) as nc:
        signal = np.array(nc.variables["ordinate_values"][:], dtype=float)
        if "actual_sampling_interval" in nc.variables:
            dt = float(np.array(nc.variables["actual_sampling_interval"][:]).ravel()[0])
        else:
            dt = 1.0
        sample_id = getattr(nc, "sample_name", path.stem)
        detector = getattr(nc, "detector_name", "Unknown")
    if isinstance(sample_id, bytes):
        sample_id = sample_id.decode("utf-8", errors="replace")
    if isinstance(detector, bytes):
        detector = detector.decode("utf-8", errors="replace")

    time_min = np.arange(len(signal)) * dt
    # Store raw signal summary in canonical-like form for provenance/archival
    return pd.DataFrame({
        "sample_id": [sample_id] * len(signal),
        "vial": pd.NA,
        "injection_time": pd.NA,
        "peak_name": [detector] * len(signal),
        "rt_min": time_min,
        "area": signal,
        "height": pd.NA,
        "usp_resolution": pd.NA,
        "usp_tailing": pd.NA,
        "usp_plates": pd.NA,
        "amount": pd.NA,
        "source_file": str(path),
        "source_sha256": sha,
        "software_origin": "aia_cdf",
    })