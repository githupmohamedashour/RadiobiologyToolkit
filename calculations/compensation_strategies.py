"""
Compensation Strategy Comparison — additive extension to the Treatment Gap
module.

This module does NOT modify calculations.interruption or calculations.bed.
It consumes the BED loss already computed by calculations.interruption.
analyze_gap() and generates alternative compensation scenarios (conventional
2 Gy fractions, a user-chosen fraction size, hyperfractionated/BID delivery,
and combined strategies) so they can be compared side by side.

Note: an earlier version of this module also wrapped module 2's original
single-extra-fraction solver as a "Current Method" comparison row. That
option has been removed: for many real gaps it solves for a single
fraction of clinically undeliverable size (e.g. >9 Gy in one fraction),
which is not a practical recommendation. The four strategies below are now
the only compensation options surfaced to the user.

Reference: RCR, The Timely Delivery of Radical Radiotherapy, 4th Ed.
(discussion of compensation options including altered fractionation and
treating through weekends); Withers HR et al., Acta Oncol 1988 (repopulation
rationale for accelerated compensation); ICRU 83 (BID/hyperfractionation
interfraction interval convention, commonly >=6h to allow sublethal damage
repair).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from calculations.repopulation import additional_fractions_needed
from calculations.eqd2 import eqd2_from_bed


@dataclass
class CompensationStrategyResult:
    strategy: str
    extra_fractions: float
    dose_per_fraction_gy: float
    fractions_per_day: int
    extra_days: int
    final_bed_gy: float
    final_eqd2_gy: float
    bed_recovery_pct: float
    new_ott_days: int
    warning: Optional[str]
    notes: str


def _extra_calendar_days(extra_fractions: float, fractions_per_day: int, treat_weekends: bool) -> int:
    """Convert a fraction count into additional calendar days, accounting for
    fractions delivered per day and whether weekends are treated."""
    if extra_fractions <= 0:
        return 0
    treatment_days_needed = math.ceil(extra_fractions / fractions_per_day)
    if treat_weekends:
        return treatment_days_needed
    # 5 treatment days per 7 calendar days when weekends are not treated.
    return math.ceil(treatment_days_needed * 7 / 5)


def _build_result(
    strategy: str,
    bed_loss_gy: float,
    alpha_beta_gy: float,
    current_effective_bed_gy: float,
    dose_per_fraction_gy: float,
    fractions_per_day: int,
    treat_weekends: bool,
    base_ott_days: int,
    warning: Optional[str],
    notes: str,
) -> CompensationStrategyResult:
    if bed_loss_gy <= 0:
        extra_fractions = 0.0
    else:
        extra_fractions = additional_fractions_needed(bed_loss_gy, alpha_beta_gy, dose_per_fraction_gy)

    additional_dose = extra_fractions * dose_per_fraction_gy
    restored_bed = additional_dose * (1 + dose_per_fraction_gy / alpha_beta_gy)
    final_bed = current_effective_bed_gy + restored_bed
    final_eqd2 = eqd2_from_bed(final_bed, alpha_beta_gy)
    recovery_pct = (restored_bed / bed_loss_gy * 100) if bed_loss_gy > 0 else 100.0

    extra_days = _extra_calendar_days(extra_fractions, fractions_per_day, treat_weekends)
    new_ott = base_ott_days + extra_days

    return CompensationStrategyResult(
        strategy=strategy, extra_fractions=extra_fractions, dose_per_fraction_gy=dose_per_fraction_gy,
        fractions_per_day=fractions_per_day, extra_days=extra_days, final_bed_gy=final_bed,
        final_eqd2_gy=final_eqd2, bed_recovery_pct=min(100.0, recovery_pct), new_ott_days=new_ott,
        warning=warning, notes=notes,
    )


def conventional_2gy_strategy(
    bed_loss_gy: float, alpha_beta_gy: float, current_effective_bed_gy: float, base_ott_days: int,
) -> CompensationStrategyResult:
    return _build_result(
        strategy="Conventional 2 Gy", bed_loss_gy=bed_loss_gy, alpha_beta_gy=alpha_beta_gy,
        current_effective_bed_gy=current_effective_bed_gy, dose_per_fraction_gy=2.0,
        fractions_per_day=1, treat_weekends=False, base_ott_days=base_ott_days, warning=None,
        notes="Standard, widely-accepted approach: add whole 2 Gy fractions at the end of "
              "treatment. Simple to schedule and dosimetrically conservative, but adds the most "
              "calendar time of the standard options and may not fully offset rapid repopulation.",
    )


def user_defined_strategy(
    bed_loss_gy: float, alpha_beta_gy: float, current_effective_bed_gy: float,
    dose_per_fraction_gy: float, base_ott_days: int,
) -> CompensationStrategyResult:
    return _build_result(
        strategy=f"User-defined ({dose_per_fraction_gy:g} Gy)", bed_loss_gy=bed_loss_gy,
        alpha_beta_gy=alpha_beta_gy, current_effective_bed_gy=current_effective_bed_gy,
        dose_per_fraction_gy=dose_per_fraction_gy, fractions_per_day=1, treat_weekends=False,
        base_ott_days=base_ott_days, warning=None,
        notes="Custom fraction size chosen to balance fractions-needed against late-toxicity risk "
              "per fraction; larger fractions restore BED in fewer fractions but carry a higher "
              "d/(alpha/beta) ratio for late-responding normal tissue in the treated volume.",
    )


def hyperfractionation_bid_strategy(
    bed_loss_gy: float, alpha_beta_gy: float, current_effective_bed_gy: float,
    dose_per_fraction_gy: float, fractions_per_day: int, min_interfraction_interval_hours: float,
    base_ott_days: int,
) -> CompensationStrategyResult:
    warning = None
    if fractions_per_day > 1 and min_interfraction_interval_hours < 6.0:
        warning = (
            f"⚠ {min_interfraction_interval_hours:g}h interfraction interval is below the "
            "commonly recommended minimum of 6h for sublethal damage repair between fractions."
        )
    return _build_result(
        strategy=f"Hyperfractionation BID ({dose_per_fraction_gy:g} Gy x{fractions_per_day}/day)",
        bed_loss_gy=bed_loss_gy, alpha_beta_gy=alpha_beta_gy,
        current_effective_bed_gy=current_effective_bed_gy, dose_per_fraction_gy=dose_per_fraction_gy,
        fractions_per_day=fractions_per_day, treat_weekends=False, base_ott_days=base_ott_days,
        warning=warning,
        notes="Twice-daily treatment compresses compensation into fewer calendar days, directly "
              "countering accelerated repopulation, at the cost of increased logistical burden and "
              "a requirement for adequate interfraction spacing to allow normal-tissue repair.",
    )


def combined_strategy(
    bed_loss_gy: float, alpha_beta_gy: float, current_effective_bed_gy: float,
    dose_per_fraction_gy: float, fractions_per_day: int, treat_weekends: bool,
    min_interfraction_interval_hours: float, base_ott_days: int,
) -> CompensationStrategyResult:
    warning = None
    if fractions_per_day > 1 and min_interfraction_interval_hours < 6.0:
        warning = (
            f"⚠ {min_interfraction_interval_hours:g}h interfraction interval is below the "
            "commonly recommended minimum of 6h for sublethal damage repair between fractions."
        )
    label_bits = []
    if fractions_per_day > 1:
        label_bits.append(f"BID x{fractions_per_day}/day")
    if treat_weekends:
        label_bits.append("Weekends")
    label = " + ".join(label_bits) if label_bits else "Combined"
    return _build_result(
        strategy=f"Combined ({label}, {dose_per_fraction_gy:g} Gy)", bed_loss_gy=bed_loss_gy,
        alpha_beta_gy=alpha_beta_gy, current_effective_bed_gy=current_effective_bed_gy,
        dose_per_fraction_gy=dose_per_fraction_gy, fractions_per_day=fractions_per_day,
        treat_weekends=treat_weekends, base_ott_days=base_ott_days, warning=warning,
        notes="Combines multiple acceleration strategies (BID delivery and/or weekend treatment) "
              "for the shortest achievable overall treatment time; requires the most departmental "
              "resource coordination and the most careful normal-tissue interval management.",
    )
