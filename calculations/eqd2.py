"""
EQD2 (Equivalent Dose in 2 Gy fractions) calculations.

Model: EQD2 = D * (d + alpha/beta) / (2 + alpha/beta)
Equivalently derived from BED: EQD2 = BED / (1 + 2/(alpha/beta))
Reference: ICRU 83; Bentzen et al., 2012 (GEC-ESTRO); Fowler 2010.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import numpy as np

from calculations.bed import calculate_bed, InvalidRadiobiologyInput


@dataclass
class EQD2Result:
    total_dose_gy: float
    dose_per_fraction_gy: float
    alpha_beta_gy: float
    bed_gy: float
    eqd2_gy: float
    steps: List[str] = field(default_factory=list)


def calculate_eqd2(
    n_fractions: float,
    dose_per_fraction_gy: float,
    alpha_beta_gy: float,
) -> EQD2Result:
    """Calculate EQD2 from a fractionation schedule via BED.

    Raises:
        InvalidRadiobiologyInput: propagated from calculate_bed for invalid inputs.
    """
    bed_result = calculate_bed(n_fractions, dose_per_fraction_gy, alpha_beta_gy)
    total_dose = bed_result.total_dose_gy
    eqd2 = bed_result.bed_gy / (1 + 2 / alpha_beta_gy)

    steps = list(bed_result.steps) + [
        r"EQD2 = \dfrac{BED}{1 + \dfrac{2}{\alpha/\beta}}",
        rf"EQD2 = \dfrac{{{bed_result.bed_gy:.2f}}}{{1 + \dfrac{{2}}{{{alpha_beta_gy:g}}}}}",
        rf"EQD2 = {eqd2:.2f}\ \text{{Gy}}_{{2}}",
    ]

    return EQD2Result(
        total_dose_gy=total_dose,
        dose_per_fraction_gy=dose_per_fraction_gy,
        alpha_beta_gy=alpha_beta_gy,
        bed_gy=bed_result.bed_gy,
        eqd2_gy=eqd2,
        steps=steps,
    )


def eqd2_from_bed(bed_gy: float, alpha_beta_gy: float) -> float:
    """Convert an already-computed BED directly to EQD2."""
    if alpha_beta_gy <= 0:
        raise InvalidRadiobiologyInput("Alpha/beta must be > 0 Gy.")
    return bed_gy / (1 + 2 / alpha_beta_gy)


def bed_from_eqd2(eqd2_gy: float, alpha_beta_gy: float) -> float:
    """Inverse of eqd2_from_bed: convert an EQD2 value back to BED in the
    same alpha/beta system. Used e.g. to convert an organ's EQD2 tolerance
    into a BED budget for accumulation/headroom calculations."""
    if alpha_beta_gy <= 0:
        raise InvalidRadiobiologyInput("Alpha/beta must be > 0 Gy.")
    return eqd2_gy * (1 + 2 / alpha_beta_gy)


def eqd2_vs_dose_per_fraction(
    n_fractions: float, alpha_beta_gy: float, d_max_gy: float = 10.0, points: int = 100
) -> tuple[np.ndarray, np.ndarray]:
    """Return arrays (dose_per_fraction, EQD2) for plotting."""
    d = np.linspace(0.05, d_max_gy, points)
    bed = n_fractions * d * (1 + d / alpha_beta_gy)
    eqd2 = bed / (1 + 2 / alpha_beta_gy)
    return d, eqd2


def compare_schedules(
    schedules: list[dict],
) -> list[EQD2Result]:
    """Compute EQD2/BED for a list of schedules.

    Each schedule dict must have keys: name, n_fractions, dose_per_fraction_gy,
    alpha_beta_gy. Used by the Fractionation Comparison feature (unlimited schedules).
    """
    results = []
    for sch in schedules:
        r = calculate_eqd2(
            sch["n_fractions"], sch["dose_per_fraction_gy"], sch["alpha_beta_gy"]
        )
        results.append(r)
    return results
