"""
BED (Biologically Effective Dose) calculations.

Model: BED = n * d * (1 + d / (alpha/beta))
Reference: Fowler JF, 1989. Br J Radiol. / ICRU 83 / Joiner & van der Kogel,
Basic Clinical Radiobiology, 5th Ed.

All functions are pure, typed, and side-effect free so they can be reused
by any page or unit-tested in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import numpy as np


class InvalidRadiobiologyInput(ValueError):
    """Raised when a physically or clinically invalid input is supplied."""


@dataclass
class BEDResult:
    n_fractions: float
    dose_per_fraction_gy: float
    alpha_beta_gy: float
    total_dose_gy: float
    bed_gy: float
    steps: List[str] = field(default_factory=list)


def calculate_bed(
    n_fractions: float,
    dose_per_fraction_gy: float,
    alpha_beta_gy: float,
) -> BEDResult:
    """Calculate BED using the linear-quadratic model.

    Args:
        n_fractions: Number of fractions (n). Must be > 0.
        dose_per_fraction_gy: Dose per fraction (d) in Gy. Must be > 0.
        alpha_beta_gy: Tissue alpha/beta ratio in Gy. Must be > 0.

    Returns:
        BEDResult containing the computed BED and a step-by-step derivation
        suitable for direct display in the UI.

    Raises:
        InvalidRadiobiologyInput: if any input is non-physical.
    """
    if n_fractions <= 0:
        raise InvalidRadiobiologyInput("Number of fractions must be > 0.")
    if dose_per_fraction_gy <= 0:
        raise InvalidRadiobiologyInput("Dose per fraction must be > 0 Gy.")
    if alpha_beta_gy <= 0:
        raise InvalidRadiobiologyInput("Alpha/beta must be > 0 Gy.")

    total_dose = n_fractions * dose_per_fraction_gy
    rbe_factor = 1 + dose_per_fraction_gy / alpha_beta_gy
    bed = total_dose * rbe_factor

    steps = [
        r"BED = n \times d \times \left(1 + \dfrac{d}{\alpha/\beta}\right)",
        rf"BED = {n_fractions:g} \times {dose_per_fraction_gy:g} \times "
        rf"\left(1 + \dfrac{{{dose_per_fraction_gy:g}}}{{{alpha_beta_gy:g}}}\right)",
        rf"BED = {total_dose:g} \times \left(1 + {dose_per_fraction_gy/alpha_beta_gy:.4f}\right)",
        rf"BED = {total_dose:g} \times {rbe_factor:.4f}",
        rf"BED = {bed:.2f}\ \text{{Gy}}_{{{alpha_beta_gy:g}}}",
    ]

    return BEDResult(
        n_fractions=n_fractions,
        dose_per_fraction_gy=dose_per_fraction_gy,
        alpha_beta_gy=alpha_beta_gy,
        total_dose_gy=total_dose,
        bed_gy=bed,
        steps=steps,
    )


def bed_vs_dose_per_fraction(
    n_fractions: float, alpha_beta_gy: float, d_max_gy: float = 10.0, points: int = 100
) -> tuple[np.ndarray, np.ndarray]:
    """Return arrays (dose_per_fraction, BED) for plotting BED vs d."""
    d = np.linspace(0.05, d_max_gy, points)
    bed = n_fractions * d * (1 + d / alpha_beta_gy)
    return d, bed


def bed_vs_fractions(
    dose_per_fraction_gy: float, alpha_beta_gy: float, n_max: int = 40, points: int = 100
) -> tuple[np.ndarray, np.ndarray]:
    """Return arrays (n_fractions, BED) for plotting BED vs number of fractions."""
    n = np.linspace(1, n_max, points)
    bed = n * dose_per_fraction_gy * (1 + dose_per_fraction_gy / alpha_beta_gy)
    return n, bed


def bed_alpha_beta_sensitivity(
    n_fractions: float, dose_per_fraction_gy: float, ab_min: float = 1.0, ab_max: float = 15.0, points: int = 100
) -> tuple[np.ndarray, np.ndarray]:
    """Return arrays (alpha_beta, BED) showing sensitivity of BED to alpha/beta."""
    ab = np.linspace(ab_min, ab_max, points)
    total_dose = n_fractions * dose_per_fraction_gy
    bed = total_dose * (1 + dose_per_fraction_gy / ab)
    return ab, bed


def classify_bed_regimen(dose_per_fraction_gy: float, alpha_beta_gy: float) -> str:
    """Qualitative classification of fractionation aggressiveness.

    Uses the ratio d/(alpha/beta) as the standard indicator: values >> 1
    indicate a regimen that spares late-responding (low alpha/beta) tissue
    less well, i.e. a more "hypofractionated"/aggressive-per-fraction regimen.
    """
    ratio = dose_per_fraction_gy / alpha_beta_gy
    if ratio < 0.15:
        return "Conventional / mildly hypofractionated regimen relative to this tissue."
    if ratio < 0.5:
        return "Moderately hypofractionated regimen; increased biological effect per fraction."
    if ratio < 1.5:
        return "Hypofractionated regimen; substantial biological effect per fraction — evaluate late-toxicity risk carefully."
    return "Highly hypofractionated / ablative (e.g. SBRT-like) regimen; LQ model accuracy at these doses is debated in the literature."
