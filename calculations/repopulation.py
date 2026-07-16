"""
Accelerated tumor repopulation model.

Model: BED_loss(T) = k * max(0, T - Tk)
where T is the overall elapsed treatment time in days, Tk is the onset time
of accelerated repopulation (days), and k is the BED lost per day thereafter
(Gy/day, in the same alpha/beta system as the delivered BED).

Reference: Withers HR et al., 1988, Int J Radiat Oncol Biol Phys;
Royal College of Radiologists (RCR) - The Timely Delivery of Radical
Radiotherapy: Guidelines for the Management of Unscheduled Treatment
Interruptions, 4th Edition.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RepopulationLoss:
    elapsed_days: float
    tk_days: float
    k_gy_per_day: float
    bed_loss_gy: float
    days_beyond_tk: float


def bed_loss_from_repopulation(
    elapsed_days: float, tk_days: float, k_gy_per_day: float
) -> RepopulationLoss:
    """Calculate BED lost to accelerated repopulation over elapsed treatment time."""
    days_beyond_tk = max(0.0, elapsed_days - tk_days)
    bed_loss = k_gy_per_day * days_beyond_tk
    return RepopulationLoss(
        elapsed_days=elapsed_days,
        tk_days=tk_days,
        k_gy_per_day=k_gy_per_day,
        bed_loss_gy=bed_loss,
        days_beyond_tk=days_beyond_tk,
    )


def compensation_dose_per_fraction(
    bed_loss_gy: float, alpha_beta_gy: float, n_extra_fractions: float
) -> float:
    """Solve the LQ equation for the dose-per-fraction needed to recover a
    given BED loss over a chosen number of extra fractions.

    BED_extra = n_extra * d * (1 + d/(a/b))  ==>  quadratic in d.
    """
    if n_extra_fractions <= 0:
        raise ValueError("n_extra_fractions must be > 0")
    a = n_extra_fractions / alpha_beta_gy
    b = n_extra_fractions
    c = -bed_loss_gy
    disc = b ** 2 - 4 * a * c
    if disc < 0:
        raise ValueError("No physical solution for the given inputs.")
    d = (-b + disc ** 0.5) / (2 * a)
    return max(0.0, d)


def additional_fractions_needed(
    bed_loss_gy: float, alpha_beta_gy: float, dose_per_fraction_gy: float
) -> float:
    """Solve for the number of additional fractions (at a fixed dose/fraction)
    needed to recover a given BED loss."""
    rbe_factor = 1 + dose_per_fraction_gy / alpha_beta_gy
    if rbe_factor <= 0:
        raise ValueError("Invalid alpha/beta or dose per fraction.")
    return bed_loss_gy / (dose_per_fraction_gy * rbe_factor)
