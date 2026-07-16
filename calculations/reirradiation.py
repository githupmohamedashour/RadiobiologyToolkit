"""
Re-irradiation: multi-course BED/EQD2 accumulation and organ tolerance tracking,
with configurable inter-course biological recovery models.

Standard approach: convert every course to a common alpha/beta system (the
organ-at-risk's alpha/beta), optionally discount earlier courses' BED for
time-dependent "recovery" of subclinical damage, sum the resulting BEDs, and
compare the cumulative EQD2 against a literature tolerance.

IMPORTANT — recovery is NOT a validated, universally agreed model. The
magnitude and time-course of normal-tissue "recovery" between radiotherapy
courses is one of the most debated areas of re-irradiation radiobiology:
estimates vary by organ, by endpoint, and by author, and for some tissues
(e.g. spinal cord) any assumed recovery is deliberately conservative because
under-estimating retained damage risks a catastrophic late toxicity. The
recovery models below are illustrative parameterizations of the *shape* of
recovery reported in the literature (fraction recovered increasing with
time, saturating at a cap), NOT validated per-patient dose limits. The
default ("none") reproduces the original, fully conservative no-recovery
behavior and should be the starting point for any real clinical discussion.

Reference: Nieder C, Milas L, Ang KK. Tissue tolerance to reirradiation.
Semin Radiat Oncol. 2000;10(3):200-209 (qualitative recovery time-course by
organ); Nieder C et al., Strahlenther Onkol, various; QUANTEC (IJROBP, 2010).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd

from calculations.bed import calculate_bed
from calculations.eqd2 import eqd2_from_bed, bed_from_eqd2
from calculations.repopulation import compensation_dose_per_fraction


@dataclass
class CourseInput:
    name: str
    technique: str
    date: str
    n_fractions: float
    dose_per_fraction_gy: float


@dataclass
class CourseResult:
    name: str
    technique: str
    date: str
    total_dose_gy: float
    bed_gy: float                 # BED delivered by this course, undiscounted
    years_elapsed: float          # years between this course and the reference date
    recovery_fraction: float      # fraction of BED assumed "recovered" (0 if none/most recent)
    effective_bed_gy: float       # bed_gy * (1 - recovery_fraction); this is what's summed
    eqd2_gy: float                # EQD2 of the undiscounted BED (for reference/reporting)


@dataclass
class ReirradiationSummary:
    organ: str
    alpha_beta_gy: float
    tolerance_eqd2_gy: float
    recovery_model: str
    courses: List[CourseResult]
    accumulated_bed_gy: float             # sum of undiscounted BEDs (fully conservative)
    accumulated_eqd2_gy: float            # EQD2 of accumulated_bed_gy
    effective_accumulated_bed_gy: float   # sum of recovery-discounted BEDs
    effective_accumulated_eqd2_gy: float  # EQD2 of effective_accumulated_bed_gy (used for risk)
    remaining_eqd2_gy: float
    percent_of_tolerance_used: float
    risk_level: str


@dataclass
class RecoveryModel:
    key: str
    label: str
    description: str
    recovery_rate_per_year: float   # fraction of BED considered recovered per year elapsed
    max_recovery_fraction: float    # cap on total recoverable fraction
    reference: str


RECOVERY_MODELS: Dict[str, RecoveryModel] = {
    "none": RecoveryModel(
        key="none", label="None (fully conservative — recommended default)",
        description="No biological recovery assumed. All prior BED is retained indefinitely. "
                     "This is the safest assumption and matches standard QUANTEC-style accumulation.",
        recovery_rate_per_year=0.0, max_recovery_fraction=0.0,
        reference="QUANTEC, IJROBP 2010 (conservative accumulation convention).",
    ),
    "spinal_cord_conservative": RecoveryModel(
        key="spinal_cord_conservative", label="Spinal Cord — conservative recovery",
        description="Illustrative slow-recovery model sometimes discussed for spinal cord "
                     "retreatment planning (NOT a clinical dose-limit recommendation). Caps "
                     "recovery well below what is assumed for other late-responding tissues, "
                     "reflecting the low tolerance for error in this organ.",
        recovery_rate_per_year=0.125, max_recovery_fraction=0.25,
        reference="Nieder C et al., Semin Radiat Oncol 2000 (qualitative discussion only).",
    ),
    "cns_moderate": RecoveryModel(
        key="cns_moderate", label="CNS/Brain — moderate recovery",
        description="Illustrative moderate-recovery model for brain/brainstem, reflecting "
                     "literature suggesting partial repair of subclinical damage over 1-2 years.",
        recovery_rate_per_year=0.15, max_recovery_fraction=0.40,
        reference="Nieder C et al., Semin Radiat Oncol 2000 (qualitative discussion only).",
    ),
    "generic_slow": RecoveryModel(
        key="generic_slow", label="Generic late-responding tissue — slow recovery",
        description="Conservative generic recovery curve for late-responding normal tissues "
                     "without organ-specific literature.",
        recovery_rate_per_year=0.10, max_recovery_fraction=0.30,
        reference="Illustrative parameterization; verify against organ-specific literature.",
    ),
    "generic_moderate": RecoveryModel(
        key="generic_moderate", label="Generic late-responding tissue — moderate recovery",
        description="Less conservative generic recovery curve; use only where supported by "
                     "organ-specific literature or institutional protocol.",
        recovery_rate_per_year=0.20, max_recovery_fraction=0.50,
        reference="Illustrative parameterization; verify against organ-specific literature.",
    ),
}


def _risk_level(percent_used: float) -> str:
    if percent_used < 60:
        return "green"
    if percent_used < 85:
        return "yellow"
    if percent_used < 100:
        return "orange"
    return "red"


def _recovery_fraction(years_elapsed: float, model: RecoveryModel) -> float:
    if years_elapsed <= 0:
        return 0.0
    return min(model.max_recovery_fraction, model.recovery_rate_per_year * years_elapsed)


def accumulate_courses(
    organ: str,
    alpha_beta_gy: float,
    tolerance_eqd2_gy: float,
    courses: List[CourseInput],
    recovery_model_key: str = "none",
    reference_date: Optional[pd.Timestamp] = None,
) -> ReirradiationSummary:
    """Accumulate BED/EQD2 across an unlimited number of prior + planned courses
    for a single organ at risk, expressed in that organ's alpha/beta system.

    Args:
        recovery_model_key: key into RECOVERY_MODELS. "none" reproduces the
            original fully-conservative (no recovery) behavior.
        reference_date: the date recovery is measured relative to (elapsed
            time = reference_date - course_date). Defaults to the latest
            parseable course date, i.e. the most recent/planned course.
    """
    model = RECOVERY_MODELS.get(recovery_model_key, RECOVERY_MODELS["none"])

    parsed_dates: List[Optional[pd.Timestamp]] = []
    for c in courses:
        try:
            parsed_dates.append(pd.to_datetime(c.date))
        except (ValueError, TypeError):
            parsed_dates.append(None)

    if reference_date is None:
        valid_dates = [d for d in parsed_dates if d is not None]
        reference_date = max(valid_dates) if valid_dates else None

    course_results: List[CourseResult] = []
    total_bed = 0.0
    total_effective_bed = 0.0

    for c, d in zip(courses, parsed_dates):
        bed_r = calculate_bed(c.n_fractions, c.dose_per_fraction_gy, alpha_beta_gy)
        eqd2 = eqd2_from_bed(bed_r.bed_gy, alpha_beta_gy)

        years_elapsed = 0.0
        if reference_date is not None and d is not None:
            years_elapsed = max(0.0, (reference_date - d).days / 365.25)
        recovery_frac = _recovery_fraction(years_elapsed, model)
        effective_bed = bed_r.bed_gy * (1 - recovery_frac)

        total_bed += bed_r.bed_gy
        total_effective_bed += effective_bed

        course_results.append(
            CourseResult(
                name=c.name, technique=c.technique, date=c.date,
                total_dose_gy=bed_r.total_dose_gy, bed_gy=bed_r.bed_gy,
                years_elapsed=years_elapsed, recovery_fraction=recovery_frac,
                effective_bed_gy=effective_bed, eqd2_gy=eqd2,
            )
        )

    accumulated_eqd2 = eqd2_from_bed(total_bed, alpha_beta_gy)
    effective_accumulated_eqd2 = eqd2_from_bed(total_effective_bed, alpha_beta_gy)
    remaining = max(0.0, tolerance_eqd2_gy - effective_accumulated_eqd2)
    percent_used = (effective_accumulated_eqd2 / tolerance_eqd2_gy * 100) if tolerance_eqd2_gy > 0 else 0.0

    return ReirradiationSummary(
        organ=organ, alpha_beta_gy=alpha_beta_gy, tolerance_eqd2_gy=tolerance_eqd2_gy,
        recovery_model=model.key, courses=course_results,
        accumulated_bed_gy=total_bed, accumulated_eqd2_gy=accumulated_eqd2,
        effective_accumulated_bed_gy=total_effective_bed,
        effective_accumulated_eqd2_gy=effective_accumulated_eqd2,
        remaining_eqd2_gy=remaining, percent_of_tolerance_used=percent_used,
        risk_level=_risk_level(percent_used),
    )


# ---------------------------------------------------------------------------
# Maximum tolerable dose for the current/planned course
# ---------------------------------------------------------------------------

@dataclass
class MaxTolerableCourseResult:
    organ: str
    current_course_name: str
    current_course_n_fractions: float
    other_courses_effective_bed_gy: float   # effective BED already "used up" by every OTHER course
    tolerance_bed_gy: float                 # organ tolerance, converted from EQD2 to this organ's BED
    budget_bed_gy: float                    # BED headroom available to the current course alone
    max_dose_per_fraction_gy: float         # current course's dose/fraction that exactly exhausts the budget
    max_total_physical_dose_gy: float       # = current_course_n_fractions * max_dose_per_fraction_gy
    planned_total_physical_dose_gy: float   # what the user actually entered for the current course
    headroom_gy: float                      # max_total_physical_dose - planned_total_physical_dose
    exceeds_tolerance: bool                 # True if the planned dose already exceeds the max


def max_tolerable_current_course(
    organ: str,
    alpha_beta_gy: float,
    tolerance_eqd2_gy: float,
    courses: List[CourseInput],
    recovery_model_key: str = "none",
) -> Optional[MaxTolerableCourseResult]:
    """Compute the maximum physical dose the CURRENT (most recent/planned) course
    could deliver to this organ, at its own fractionation, before cumulative
    EQD2 reaches exactly 100% of the organ's tolerance.

    The "current course" is the course with the latest parseable date (matching
    the same convention accumulate_courses uses as its recovery reference_date);
    if no course has a parseable date, the last course in the list is used.

    This holds every OTHER course's (recovery-discounted) BED fixed and solves
    the standard LQ quadratic for the current course's dose/fraction such that
    (sum of other courses' effective BED) + (current course's BED) exactly
    equals the organ's tolerance BED. This directly answers, e.g.: "the spinal
    cord already received 60 Gy/30# in a prior course — how many additional Gy
    can the current SBRT course (at its planned number of fractions) deliver
    before the cord reaches 100% of its cumulative tolerance?"

    Returns None if there are fewer than 1 course, or if the current course's
    n_fractions is not positive.
    """
    if not courses:
        return None

    parsed_dates: List[Optional[pd.Timestamp]] = []
    for c in courses:
        try:
            parsed_dates.append(pd.to_datetime(c.date))
        except (ValueError, TypeError):
            parsed_dates.append(None)

    valid_dates = [d for d in parsed_dates if d is not None]
    if valid_dates:
        reference_date = max(valid_dates)
        current_idx = max(
            range(len(courses)),
            key=lambda i: (parsed_dates[i] is not None, parsed_dates[i] or pd.Timestamp.min),
        )
    else:
        reference_date = None
        current_idx = len(courses) - 1

    current_course = courses[current_idx]
    if current_course.n_fractions <= 0:
        return None

    other_courses = [c for i, c in enumerate(courses) if i != current_idx]
    other_summary = accumulate_courses(
        organ, alpha_beta_gy, tolerance_eqd2_gy, other_courses,
        recovery_model_key=recovery_model_key, reference_date=reference_date,
    )
    other_effective_bed = other_summary.effective_accumulated_bed_gy

    tolerance_bed = bed_from_eqd2(tolerance_eqd2_gy, alpha_beta_gy)
    budget_bed = max(0.0, tolerance_bed - other_effective_bed)

    if budget_bed <= 0:
        max_dose_per_fraction = 0.0
    else:
        max_dose_per_fraction = compensation_dose_per_fraction(
            budget_bed, alpha_beta_gy, current_course.n_fractions
        )

    max_total_physical_dose = current_course.n_fractions * max_dose_per_fraction
    planned_total_physical_dose = current_course.n_fractions * current_course.dose_per_fraction_gy
    headroom = max_total_physical_dose - planned_total_physical_dose

    return MaxTolerableCourseResult(
        organ=organ, current_course_name=current_course.name,
        current_course_n_fractions=current_course.n_fractions,
        other_courses_effective_bed_gy=other_effective_bed, tolerance_bed_gy=tolerance_bed,
        budget_bed_gy=budget_bed, max_dose_per_fraction_gy=max_dose_per_fraction,
        max_total_physical_dose_gy=max_total_physical_dose,
        planned_total_physical_dose_gy=planned_total_physical_dose,
        headroom_gy=headroom, exceeds_tolerance=headroom < 0,
    )


def max_tolerable_constraint_status(budget_bed_gy: float, tolerance_bed_gy: float, warning_threshold_pct: float = 15.0) -> str:
    """Three-tier status describing how much BED budget remains for a
    planned course, given what prior courses have already used:

        EXCEEDED — prior courses alone have already used up the full
                   tolerance; no budget remains (budget_bed_gy <= 0).
        WARNING  — some budget remains, but less than warning_threshold_pct
                   of the total tolerance.
        PASS     — comfortable budget remains.

    This is a threshold label on already-computed values (from
    max_tolerable_current_course), not a new radiobiological model — no
    BED/EQD2 formula is evaluated here.
    """
    if budget_bed_gy <= 0:
        return "EXCEEDED"
    if tolerance_bed_gy <= 0:
        return "WARNING"
    percent_remaining = budget_bed_gy / tolerance_bed_gy * 100
    return "PASS" if percent_remaining >= warning_threshold_pct else "WARNING"
