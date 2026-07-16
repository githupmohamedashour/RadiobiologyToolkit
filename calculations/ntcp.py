"""
Normal Tissue Complication Probability (NTCP) - Lyman-Kutcher-Burman (LKB) model.

NTCP(D) = Phi( (D - TD50(v)) / (m * TD50(v)) )
TD50(v) = TD50(1) / v^n

Reference: Lyman JT, 1985, Radiat Res; Kutcher & Burman, 1989, IJROBP.
Default parameters from Emami 1991 / QUANTEC updates where available.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm


@dataclass
class LKBParameters:
    td50_1_gy: float  # TD50 for uniform whole-organ irradiation
    m: float           # slope parameter
    n: float            # volume effect parameter (0 = serial, 1 = parallel)


# A small illustrative default parameter set (Burman et al. 1991 compilation).
DEFAULT_LKB_PARAMS: dict[str, LKBParameters] = {
    "Spinal Cord": LKBParameters(66.5, 0.175, 0.05),
    "Brainstem": LKBParameters(65.0, 0.15, 0.16),
    "Lung": LKBParameters(24.5, 0.18, 0.87),
    "Heart": LKBParameters(48.0, 0.10, 0.35),
    "Kidney": LKBParameters(28.0, 0.10, 0.70),
    "Rectum": LKBParameters(80.0, 0.15, 0.09),
    "Bladder": LKBParameters(80.0, 0.11, 0.5),
    "Parotid": LKBParameters(28.4, 0.18, 0.70),
}


def ntcp_lkb(eud_gy: float, params: LKBParameters) -> float:
    """Compute NTCP given an EUD (effective/equivalent uniform dose) and LKB params."""
    td50_v = params.td50_1_gy  # EUD already folds in volume; TD50(1) applies to EUD form
    t = (eud_gy - td50_v) / (params.m * td50_v)
    return float(norm.cdf(t))


def ntcp_curve(
    params: LKBParameters, d_max_gy: float = 100.0, points: int = 200
) -> tuple[np.ndarray, np.ndarray]:
    d = np.linspace(0.1, d_max_gy, points)
    t = (d - params.td50_1_gy) / (params.m * params.td50_1_gy)
    ntcp = norm.cdf(t)
    return d, ntcp
