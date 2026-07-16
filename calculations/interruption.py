"""
Treatment Gap Compensation engine.

Combines the LQ model (calculations.bed) with the accelerated repopulation
model (calculations.repopulation) to quantify the biological impact of an
unscheduled treatment gap and recommend compensation, in line with the RCR
"Timely Delivery of Radical Radiotherapy" guidelines.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

from calculations.bed import calculate_bed
from calculations.repopulation import (
    bed_loss_from_repopulation,
    compensation_dose_per_fraction,
    additional_fractions_needed,
)


@dataclass
class GapAnalysisResult:
    original_bed_gy: float
    overall_treatment_time_days: int
    bed_loss_gy: float
    current_effective_bed_gy: float
    required_compensation_bed_gy: float
    recommended_extra_fractions: float
    recommended_dose_per_fraction_gy: float
    traffic_light: str
    recommendation: str
    timeline_days: List[str] = field(default_factory=list)


def _traffic_light(gap_days: int, max_recommended_gap_days: float) -> str:
    if gap_days <= 0:
        return "green"
    ratio = gap_days / max(max_recommended_gap_days, 1e-6)
    if ratio <= 0.5:
        return "green"
    if ratio <= 1.0:
        return "yellow"
    if ratio <= 1.5:
        return "orange"
    return "red"


def analyze_gap(
    start_date: date,
    n_fractions_planned: int,
    dose_per_fraction_gy: float,
    alpha_beta_gy: float,
    gap_start: Optional[date],
    gap_end: Optional[date],
    tk_days: float,
    k_gy_per_day: float,
    max_recommended_gap_days: float = 5.0,
    extra_fraction_dose_gy: Optional[float] = None,
) -> GapAnalysisResult:
    """Full gap-compensation analysis.

    Args:
        start_date: Treatment start date.
        n_fractions_planned: Planned number of fractions (5/week assumed by caller
            for overall time; overall treatment time is passed in via gap dates).
        dose_per_fraction_gy: Planned dose per fraction.
        alpha_beta_gy: Tumor alpha/beta.
        gap_start / gap_end: Inclusive calendar dates of the gap (None if no gap).
        tk_days: Onset of accelerated repopulation (days from start).
        k_gy_per_day: BED lost per day beyond Tk.
        max_recommended_gap_days: RCR-style threshold used for traffic-light banding.
        extra_fraction_dose_gy: If provided, compensation is expressed as a number
            of extra fractions at this dose; otherwise a single-fraction dose is
            solved for a fixed number of extra fractions (default 1).

    Returns:
        GapAnalysisResult with all outputs required for Module 2 UI.
    """
    original = calculate_bed(n_fractions_planned, dose_per_fraction_gy, alpha_beta_gy)

    gap_days = 0
    if gap_start and gap_end:
        gap_days = max(0, (gap_end - gap_start).days + 1)

    # Overall treatment time = planned weeks (5 fx/week) + inserted gap
    planned_weeks = n_fractions_planned / 5.0
    planned_calendar_days = round(planned_weeks * 7) - 2  # last day, not a full extra week
    overall_treatment_time = int(planned_calendar_days + gap_days)

    loss = bed_loss_from_repopulation(overall_treatment_time, tk_days, k_gy_per_day)
    current_effective_bed = original.bed_gy - loss.bed_loss_gy

    if extra_fraction_dose_gy:
        extra_fractions = additional_fractions_needed(
            loss.bed_loss_gy, alpha_beta_gy, extra_fraction_dose_gy
        )
        recommended_dose = extra_fraction_dose_gy
    else:
        extra_fractions = 1.0
        recommended_dose = (
            compensation_dose_per_fraction(loss.bed_loss_gy, alpha_beta_gy, extra_fractions)
            if loss.bed_loss_gy > 0
            else 0.0
        )

    light = _traffic_light(gap_days, max_recommended_gap_days)

    if gap_days == 0:
        recommendation = "No treatment gap recorded. Continue as planned."
    elif light == "green":
        recommendation = (
            "Gap is within the routinely tolerated range for this tumor type. "
            "No compensation is typically required, but document the interruption."
        )
    elif light == "yellow":
        recommendation = (
            "Gap approaches the RCR-style recommended limit. Consider compensating "
            "via extra fraction(s), dose escalation on remaining fractions, or "
            "treating on consecutive days (including weekends) where possible."
        )
    elif light == "orange":
        recommendation = (
            "Gap exceeds the recommended limit. Compensation is recommended — see the "
            "Compensation Strategy Comparison section below for clinically deliverable "
            "options (a single, unusually large make-up fraction is rarely a practical "
            "solution and is not offered as a standalone recommendation)."
        )
    else:
        recommendation = (
            "Gap substantially exceeds the recommended limit. Significant BED loss "
            "from accelerated repopulation is expected. Multidisciplinary review is "
            "recommended — see the Compensation Strategy Comparison section below for "
            "deliverable options (e.g. hyperfractionation/BID or a combined strategy) "
            "to recover tumor control probability within an acceptable overall time."
        )

    return GapAnalysisResult(
        original_bed_gy=original.bed_gy,
        overall_treatment_time_days=overall_treatment_time,
        bed_loss_gy=loss.bed_loss_gy,
        current_effective_bed_gy=current_effective_bed,
        required_compensation_bed_gy=loss.bed_loss_gy,
        recommended_extra_fractions=extra_fractions,
        recommended_dose_per_fraction_gy=recommended_dose,
        traffic_light=light,
        recommendation=recommendation,
    )


def bed_through_time_curve(
    dose_per_fraction_gy: float,
    alpha_beta_gy: float,
    tk_days: float,
    k_gy_per_day: float,
    total_days: int,
    fractions_per_week: int = 5,
) -> tuple[list[int], list[float], list[float]]:
    """Return (days, cumulative_BED_delivered, BED_loss) for a day-by-day timeline plot."""
    days = list(range(0, total_days + 1))
    cum_bed = []
    bed_loss = []
    fx_delivered = 0.0
    for d in days:
        if d > 0 and d % 7 not in (0, 6):  # crude Mon-Fri delivery pattern
            fx_delivered += fractions_per_week / 5.0
        total_dose = fx_delivered * dose_per_fraction_gy
        bed = total_dose * (1 + dose_per_fraction_gy / alpha_beta_gy)
        loss = bed_loss_from_repopulation(d, tk_days, k_gy_per_day).bed_loss_gy
        cum_bed.append(bed)
        bed_loss.append(loss)
    return days, cum_bed, bed_loss
