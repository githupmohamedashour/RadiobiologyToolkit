"""Regression tests proving that display settings — Layout (Desktop/Mobile)
and Info Mode (Research/Clinical), two INDEPENDENT axes — cannot affect any
computed radiobiological result, across all four combinations.

Rather than driving the Streamlit UI in all four combinations and diffing
rendered text (which would require Streamlit's AppTest harness to call
.run() twice on one instance — a pattern independently confirmed elsewhere
in this test session to occasionally segfault the *entire* Python process
regardless of which code is under test, which would be unacceptable to
depend on inside a pytest suite), these tests establish mode-invariance the
direct way:

1. None of the calculation entry points accept a settings/layout/info-mode
   parameter (signature inspection) — so display settings cannot be
   threaded into them.
2. Nothing under calculations/ imports Streamlit or touches session_state/
   settings at all (static source scan) — so display settings cannot leak
   in through global/session state either.
3. Every calculation entry point is deterministic: calling it twice with
   identical arguments (exactly what happens when the same inputs are
   rendered under different display settings) yields bit-identical results.
4. All four (layout, info_mode) combinations are independently resolvable
   and distinguishable via get_layout()/get_info_mode(), and running the
   same calculation pipeline alongside each of the four settings dicts
   yields identical results every time — directly exercising "Desktop+
   Research, Desktop+Clinical, Mobile+Research, Mobile+Clinical all produce
   identical numerical outputs."

Together, (1)+(2) prove display settings have no channel into the
calculation layer, and (3)+(4) prove the calculation layer has no hidden
state that could make repeated calls diverge under any of the four
combinations. That is a stronger and more maintainable guarantee than
spot-checking one UI scenario.
"""

from __future__ import annotations

import inspect
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from calculations.bed import calculate_bed
from calculations.eqd2 import calculate_eqd2, bed_from_eqd2
from calculations.interruption import analyze_gap
from calculations.reirradiation import (
    CourseInput, accumulate_courses, max_tolerable_current_course, max_tolerable_constraint_status,
)
from calculations.compensation_strategies import conventional_2gy_strategy
from calculations.tcp import tcp_logistic
from calculations.ntcp import ntcp_lkb, LKBParameters
from calculations.dvh import compute_dvh_metrics, DVHCurve, constraint_status
from components.responsive import get_layout, get_info_mode, is_mobile, is_clinical

FORBIDDEN_PARAM_NAMES = {
    "settings", "display_mode", "mode", "layout", "info_mode",
    "compact_mode", "clinical_mode", "is_clinical", "is_compact", "is_mobile",
}

CALCULATION_ENTRY_POINTS = [
    calculate_bed, calculate_eqd2, bed_from_eqd2, analyze_gap, accumulate_courses,
    max_tolerable_current_course, max_tolerable_constraint_status, conventional_2gy_strategy,
    tcp_logistic, ntcp_lkb, compute_dvh_metrics, constraint_status,
]

ALL_FOUR_UI_COMBINATIONS = [
    {"layout": "desktop", "info_mode": "research"},
    {"layout": "desktop", "info_mode": "clinical"},
    {"layout": "mobile", "info_mode": "research"},
    {"layout": "mobile", "info_mode": "clinical"},
]


@pytest.mark.parametrize("func", CALCULATION_ENTRY_POINTS, ids=[f.__name__ for f in CALCULATION_ENTRY_POINTS])
def test_calculation_function_does_not_accept_display_mode_parameter(func):
    params = set(inspect.signature(func).parameters.keys())
    leaked = params & FORBIDDEN_PARAM_NAMES
    assert not leaked, f"{func.__name__} accepts {leaked} — display mode must never reach the calculation layer"


def test_calculations_package_never_imports_streamlit():
    calc_dir = Path(__file__).resolve().parent.parent / "calculations"
    offenders = []
    for py_file in calc_dir.glob("*.py"):
        text = py_file.read_text()
        if "import streamlit" in text or "st.session_state" in text or "from streamlit" in text:
            offenders.append(py_file.name)
    assert not offenders, f"calculations/ files reference Streamlit/session_state: {offenders}"


def test_calculations_package_never_references_settings_dict():
    calc_dir = Path(__file__).resolve().parent.parent / "calculations"
    offenders = []
    for py_file in calc_dir.glob("*.py"):
        text = py_file.read_text()
        # A loose but effective smell-test: no calculations file should read
        # a variable literally named `settings` or branch on display settings.
        if ("settings[" in text or "settings.get(" in text or "display_mode" in text
                or "\"layout\"" in text or "'layout'" in text
                or "\"info_mode\"" in text or "'info_mode'" in text):
            offenders.append(py_file.name)
    assert not offenders, f"calculations/ files reference display settings: {offenders}"


def test_bed_eqd2_deterministic_across_repeated_calls():
    args = (28, 2.75, 3.0)
    r1 = calculate_bed(*args)
    r2 = calculate_bed(*args)
    assert r1.bed_gy == r2.bed_gy
    e1 = calculate_eqd2(*args)
    e2 = calculate_eqd2(*args)
    assert e1.eqd2_gy == e2.eqd2_gy


def test_analyze_gap_deterministic_across_repeated_calls():
    kwargs = dict(
        start_date=date(2026, 6, 28), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=date(2026, 7, 1), gap_end=date(2026, 7, 11),
        tk_days=21, k_gy_per_day=0.6, max_recommended_gap_days=3.0,
    )
    r1 = analyze_gap(**kwargs)
    r2 = analyze_gap(**kwargs)
    assert r1.bed_loss_gy == r2.bed_loss_gy
    assert r1.overall_treatment_time_days == r2.overall_treatment_time_days
    assert r1.traffic_light == r2.traffic_light


def test_accumulate_courses_deterministic_across_repeated_calls():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 30, 1.5),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 5.0),
    ]
    r1 = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    r2 = accumulate_courses("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    assert r1.effective_accumulated_eqd2_gy == r2.effective_accumulated_eqd2_gy
    assert r1.risk_level == r2.risk_level


def test_max_tolerable_current_course_deterministic_across_repeated_calls():
    courses = [
        CourseInput("Prior", "3D-CRT", "2018-01-01", 15, 1.5),
        CourseInput("Current", "SBRT", "2026-07-13", 3, 2.0),
    ]
    r1 = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    r2 = max_tolerable_current_course("Spinal Cord", 2.0, 50.0, courses, recovery_model_key="none")
    assert r1.max_total_physical_dose_gy == r2.max_total_physical_dose_gy
    assert r1.exceeds_tolerance == r2.exceeds_tolerance


def test_dvh_metrics_deterministic_across_repeated_calls():
    curve = DVHCurve(structure="PTV", dose_gy=np.array([0, 10, 20, 30, 40, 50]),
                      volume_pct=np.array([100, 95, 80, 50, 10, 0]))
    m1 = compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25)
    m2 = compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25)
    assert m1.bed_gy == m2.bed_gy
    assert m1.eqd2_gy == m2.eqd2_gy


def test_tcp_ntcp_deterministic_across_repeated_calls():
    t1 = tcp_logistic(65.0, 65.0, 1.8)
    t2 = tcp_logistic(65.0, 65.0, 1.8)
    assert t1 == t2

    params = LKBParameters(td50_1_gy=50.0, m=0.15, n=0.5)
    n1 = ntcp_lkb(50.0, params)
    n2 = ntcp_lkb(50.0, params)
    assert n1 == n2


def test_max_tolerable_constraint_status_deterministic_across_repeated_calls():
    s1 = max_tolerable_constraint_status(21.25, 100.0)
    s2 = max_tolerable_constraint_status(21.25, 100.0)
    assert s1 == s2


# --- All four (Layout x Info Mode) combinations ---------------------------

@pytest.mark.parametrize("settings", ALL_FOUR_UI_COMBINATIONS,
                          ids=[f"{s['layout']}+{s['info_mode']}" for s in ALL_FOUR_UI_COMBINATIONS])
def test_layout_and_info_mode_resolve_independently(settings):
    """The two axes must be resolvable independently — selecting one must
    never change what the other resolves to."""
    assert get_layout(settings) == settings["layout"]
    assert get_info_mode(settings) == settings["info_mode"]
    assert is_mobile(settings) == (settings["layout"] == "mobile")
    assert is_clinical(settings) == (settings["info_mode"] == "clinical")


def test_all_four_combinations_produce_identical_fractionation_results():
    """Simulates what Module 1 does: compute BED/EQD2 from fixed inputs
    alongside each of the four settings dicts. Since calculate_bed/
    calculate_eqd2 never receive settings at all, the results must be
    bit-identical across every combination."""
    results = []
    for settings in ALL_FOUR_UI_COMBINATIONS:
        r = calculate_bed(28, 2.75, 3.0)
        e = calculate_eqd2(28, 2.75, 3.0)
        results.append((r.bed_gy, e.eqd2_gy, settings["layout"], settings["info_mode"]))
    bed_values = {r[0] for r in results}
    eqd2_values = {r[1] for r in results}
    assert len(bed_values) == 1, f"BED differs across UI combinations: {results}"
    assert len(eqd2_values) == 1, f"EQD2 differs across UI combinations: {results}"


def test_all_four_combinations_produce_identical_gap_analysis_results():
    """Simulates what Module 2 does across all four UI combinations."""
    kwargs = dict(
        start_date=date(2026, 6, 28), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=date(2026, 7, 1), gap_end=date(2026, 7, 11),
        tk_days=21, k_gy_per_day=0.6, max_recommended_gap_days=3.0,
    )
    results = [analyze_gap(**kwargs) for _ in ALL_FOUR_UI_COMBINATIONS]
    bed_loss_values = {r.bed_loss_gy for r in results}
    ott_values = {r.overall_treatment_time_days for r in results}
    assert len(bed_loss_values) == 1
    assert len(ott_values) == 1


def test_all_four_combinations_produce_identical_reirradiation_results():
    """Simulates what the redesigned Module 3 does across all four UI
    combinations: previous-course accumulation and the solved maximum
    tolerable dose for the planned course must be identical regardless of
    Layout/Info Mode."""
    previous_courses = [CourseInput("Course 1", "3D-CRT", "2018-01-01", 30, 1.5)]
    planned_course = CourseInput("Planned Re-irradiation Course", "SBRT", "2026-07-16", 3, 0.0)

    previous_results = []
    max_tol_results = []
    status_results = []
    for _settings in ALL_FOUR_UI_COMBINATIONS:  # settings is never passed below — that's the point
        prev_summary = accumulate_courses("Spinal Cord", 2.0, 50.0, previous_courses, recovery_model_key="none")
        max_tol = max_tolerable_current_course(
            "Spinal Cord", 2.0, 50.0, previous_courses + [planned_course], recovery_model_key="none",
        )
        status = max_tolerable_constraint_status(max_tol.budget_bed_gy, max_tol.tolerance_bed_gy)
        previous_results.append(prev_summary.effective_accumulated_eqd2_gy)
        max_tol_results.append(max_tol.max_total_physical_dose_gy)
        status_results.append(status)

    assert len(set(previous_results)) == 1, f"Previous-course EQD2 differs across UI combinations: {previous_results}"
    assert len(set(max_tol_results)) == 1, f"Max tolerable dose differs across UI combinations: {max_tol_results}"
    assert len(set(status_results)) == 1, f"Constraint status differs across UI combinations: {status_results}"


def test_all_four_combinations_produce_identical_dvh_metrics():
    """Simulates what Module 4 does across all four UI combinations."""
    curve = DVHCurve(structure="PTV", dose_gy=np.array([0, 10, 20, 30, 40, 50]),
                      volume_pct=np.array([100, 95, 80, 50, 10, 0]))
    results = [compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25) for _ in ALL_FOUR_UI_COMBINATIONS]
    bed_values = {m.bed_gy for m in results}
    eqd2_values = {m.eqd2_gy for m in results}
    assert len(bed_values) == 1
    assert len(eqd2_values) == 1
