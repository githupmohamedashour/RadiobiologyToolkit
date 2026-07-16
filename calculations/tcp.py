"""
Tumor Control Probability (TCP) models.

Logistic (Niemierko-style) model:
    TCP(D) = 1 / (1 + (TCD50/D)^(4*gamma50))

Reference: Niemierko A, Goitein M, 1993, Radiother Oncol;
Okunieff P et al., 1995, Int J Radiat Oncol Biol Phys (gamma50 compilation).
"""

from __future__ import annotations

import numpy as np


def tcp_logistic(dose_gy: float, tcd50_gy: float, gamma50: float) -> float:
    """Logistic TCP model. dose_gy should be in the same dose metric as tcd50 (e.g. EQD2)."""
    if dose_gy <= 0 or tcd50_gy <= 0:
        return 0.0
    return 1.0 / (1.0 + (tcd50_gy / dose_gy) ** (4 * gamma50))


def tcp_curve(
    tcd50_gy: float, gamma50: float, d_max_gy: float = 100.0, points: int = 200
) -> tuple[np.ndarray, np.ndarray]:
    d = np.linspace(0.1, d_max_gy, points)
    tcp = 1.0 / (1.0 + (tcd50_gy / d) ** (4 * gamma50))
    return d, tcp


def eud(doses_gy: np.ndarray, volumes_fraction: np.ndarray, a: float) -> float:
    """Generalized Equivalent Uniform Dose (Niemierko 1997).

    a < 0 favors cold spots (tumor-like), a > 0 favors hot spots (serial OAR-like).
    """
    doses_gy = np.asarray(doses_gy, dtype=float)
    volumes_fraction = np.asarray(volumes_fraction, dtype=float)
    volumes_fraction = volumes_fraction / volumes_fraction.sum()
    if a == 0:
        raise ValueError("EUD exponent 'a' must not be 0.")
    return float(np.sum(volumes_fraction * doses_gy ** a) ** (1 / a))
