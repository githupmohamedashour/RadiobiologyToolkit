"""Unit tests for calculations.reirradiation, including recovery model
configurability."""

from __future__ import annotations

import pytest

from calculations.reirradiation import (
    CourseInput, accumulate_courses, RECOVERY_MODELS, _recovery_fraction,
    max_tolerable_current_course, max_tolerable_constraint_status,
)


def _two_course_input():
    return [
        CourseInput("Prior", "3D-CRT", "2020-01-01", 25, 2.0),
        CourseInput("Current", "VMAT", "2026-01-01", 15, 3.0),
    ]


def test_no_recovery_model_sums_full_bed():
    courses = _two_course_input()
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    expected_bed = sum(c.n_fractions * c.dose_per_fraction_gy * (1 + c.dose_per_fraction_gy / 2.0) for c in courses)
    assert summary.accumulated_bed_gy == pytest.approx(expected_bed, rel=1e-6)
    assert summary.effective_accumulated_bed_gy == pytest.approx(expected_bed, rel=1e-6)
    for c in summary.courses:
        assert c.recovery_fraction == 0.0


def test_recovery_model_reduces_effective_bed_below_conservative():
    courses = _two_course_input()
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="spinal_cord_conservative")
    assert summary.effective_accumulated_bed_gy < summary.accumulated_bed_gy
    assert summary.effective_accumulated_eqd2_gy < summary.accumulated_eqd2_gy


def test_recovery_fraction_zero_for_most_recent_course():
    courses = _two_course_input()
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="generic_moderate")
    most_recent = summary.courses[-1]
    assert most_recent.years_elapsed == pytest.approx(0.0, abs=1e-6)
    assert most_recent.recovery_fraction == pytest.approx(0.0, abs=1e-6)


def test_recovery_fraction_capped_at_max():
    model = RECOVERY_MODELS["generic_moderate"]
    frac = _recovery_fraction(years_elapsed=100.0, model=model)
    assert frac == pytest.approx(model.max_recovery_fraction)


def test_recovery_fraction_zero_for_negative_or_zero_elapsed():
    model = RECOVERY_MODELS["generic_slow"]
    assert _recovery_fraction(0.0, model) == 0.0
    assert _recovery_fraction(-5.0, model) == 0.0


def test_risk_level_thresholds():
    courses = [CourseInput("Only", "VMAT", "2026-01-01", 1, 1.0)]
    # Force a near-zero tolerance to guarantee risk_level == "red"
    summary = accumulate_courses("Test Organ", 3.0, 0.5, courses, recovery_model_key="none")
    assert summary.risk_level == "red"


def test_unrecognized_recovery_key_falls_back_to_none():
    courses = _two_course_input()
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="not_a_real_key")
    assert summary.recovery_model == "none"
    assert summary.accumulated_bed_gy == pytest.approx(summary.effective_accumulated_bed_gy, rel=1e-6)


def test_unparseable_dates_do_not_crash_and_get_zero_recovery():
    courses = [
        CourseInput("A", "3D-CRT", "not-a-date", 25, 2.0),
        CourseInput("B", "VMAT", "also-not-a-date", 15, 3.0),
    ]
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="generic_moderate")
    for c in summary.courses:
        assert c.years_elapsed == 0.0
        assert c.recovery_fraction == 0.0


# --- max_tolerable_current_course --------------------------------------------

def test_max_tolerable_returns_none_for_no_courses():
    assert max_tolerable_current_course("Spinal Cord", 2.0, 50.0, []) is None


def test_max_tolerable_picks_latest_dated_course_as_current():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 15, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    assert r.current_course_name == "Current"


def test_max_tolerable_solution_exactly_hits_100_percent_when_reapplied():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 15, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    assert not r.exceeds_tolerance
    assert r.max_dose_per_fraction_gy > 0

    courses_at_max = [
        courses[0],
        CourseInput("Current", "SBRT", "2026-07-13", 3, r.max_dose_per_fraction_gy),
    ]
    summary = accumulate_courses("Spinal Cord", 2.0, 50.0, courses_at_max, recovery_model_key="none")
    assert summary.percent_of_tolerance_used == pytest.approx(100.0, abs=1e-6)


def test_max_tolerable_zero_budget_when_other_courses_already_exceed_tolerance():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 30, 2.0),  # BED=120 Gy2, already > 100 Gy2 tolerance-BED
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    assert r.budget_bed_gy == 0.0
    assert r.max_dose_per_fraction_gy == 0.0
    assert r.exceeds_tolerance is True
    assert r.headroom_gy < 0


def test_max_tolerable_headroom_matches_planned_vs_max():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 15, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    expected_headroom = r.max_total_physical_dose_gy - r.planned_total_physical_dose_gy
    assert r.headroom_gy == pytest.approx(expected_headroom, rel=1e-9)


def test_max_tolerable_returns_none_for_zero_fraction_current_course():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 15, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 0, 2.0),
    ]
    assert max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none") is None


def test_max_tolerable_more_prior_dose_reduces_budget():
    small_prior = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 10, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    large_prior = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 20, 2.0),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r_small = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, small_prior, recovery_model_key="none")
    r_large = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, large_prior, recovery_model_key="none")
    assert r_large.budget_bed_gy < r_small.budget_bed_gy
    assert r_large.max_dose_per_fraction_gy < r_small.max_dose_per_fraction_gy


# --- max_tolerable_constraint_status ------------------------------------

def test_constraint_status_exceeded_when_budget_zero_or_negative():
    assert max_tolerable_constraint_status(0.0, 100.0) == "EXCEEDED"
    assert max_tolerable_constraint_status(-5.0, 100.0) == "EXCEEDED"


def test_constraint_status_warning_when_budget_thin():
    # 10% of a 100 Gy tolerance remaining, threshold 15% -> WARNING
    assert max_tolerable_constraint_status(10.0, 100.0, warning_threshold_pct=15.0) == "WARNING"


def test_constraint_status_pass_when_budget_comfortable():
    # 50% of tolerance remaining -> PASS
    assert max_tolerable_constraint_status(50.0, 100.0, warning_threshold_pct=15.0) == "PASS"


def test_constraint_status_boundary_at_threshold_is_pass():
    # Exactly at the threshold percentage counts as PASS (>=), not WARNING
    assert max_tolerable_constraint_status(15.0, 100.0, warning_threshold_pct=15.0) == "PASS"


# --- Redesigned workflow: placeholder dose for the planned course --------

def test_planned_course_with_placeholder_dose_never_crashes_max_tolerable():
    """The new re-irradiation UI passes dose_per_fraction_gy=0.0 for the
    planned course (organ dose is unknown by construction — it's the
    output, not an input). This must never reach calculate_bed(), which
    would raise for a non-positive dose."""
    previous = [CourseInput("Course 1", "3D-CRT", "2018-01-01", 30, 1.5)]
    planned = CourseInput("Planned Re-irradiation Course", "SBRT", "2026-07-16", 3, 0.0)
    result = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, previous + [planned], recovery_model_key="none")
    assert result is not None
    assert result.current_course_name == "Planned Re-irradiation Course"
    assert result.max_dose_per_fraction_gy >= 0


def test_planned_course_solved_max_dose_exactly_reaches_tolerance():
    """Re-delivering the previous courses plus the planned course AT its
    solved maximum dose must land the cumulative EQD2 at exactly 100% of
    tolerance — the defining property of 'maximum tolerable dose'."""
    previous = [CourseInput("Course 1", "3D-CRT", "2018-01-01", 30, 1.5)]
    placeholder_planned = CourseInput("Planned Re-irradiation Course", "SBRT", "2026-07-16", 3, 0.0)
    result = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, previous + [placeholder_planned], recovery_model_key="none")

    at_max_planned = CourseInput("Planned Re-irradiation Course", "SBRT", "2026-07-16", 3, result.max_dose_per_fraction_gy)
    full = accumulate_courses("Spinal Cord", 2.0, 50.0, previous + [at_max_planned], recovery_model_key="none")
    assert full.percent_of_tolerance_used == pytest.approx(100.0, abs=1e-6)


def test_previous_courses_only_accumulation_excludes_planned_course():
    """accumulate_courses() on previous_courses alone (as the redesigned UI
    now calls it for the 'Previous Courses' metrics) must not be affected
    by whatever the planned course's placeholder values are."""
    previous = [CourseInput("Course 1", "3D-CRT", "2018-01-01", 30, 1.5)]
    summary_previous_only = accumulate_courses("Spinal Cord", 2.0, 50.0, previous, recovery_model_key="none")
    # Same previous courses, computed independently of any planned course,
    # must match a direct calculation with just that one course.
    expected_bed = 30 * 1.5 * (1 + 1.5 / 2.0)
    assert summary_previous_only.accumulated_bed_gy == pytest.approx(expected_bed, rel=1e-9)
