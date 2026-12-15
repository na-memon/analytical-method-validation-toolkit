"""Global configuration and acceptance criteria defaults.

Acceptance criteria are deliberately NOT hard-coded inside calculation functions.
They are supplied here as defaults and can be overridden per study.
"""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class AcceptanceCriteria:
    # Linearity
    r2_min: float = 0.995
    # LOD / LOQ (signal-to-noise or 3.3σ/S, 10σ/S)
    lod_snr_min: float = 3.0
    loq_snr_min: float = 10.0
    # Accuracy (recovery %)
    recovery_low: float = 80.0
    recovery_high: float = 120.0
    # Precision (%RSD)
    rsd_max_repeatability: float = 2.0
    rsd_max_intermediate: float = 5.0
    # Confidence level for precision intervals
    ci_level: float = 0.95

DEFAULT_CRITERIA = AcceptanceCriteria()