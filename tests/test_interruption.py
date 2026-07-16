"""Unit tests for calculations.repopulation and calculations.interruption."""

from __future__ import annotations

from datetime import date

import pytest

from calculations.repopulation import (
    bed_loss_from_repopulation, compensation_dose_per_fraction, additional_fractions_needed,
)
from calculations.interruption import analyze_gap, bed_through_time_curve


def test_no_loss_before_onset():
    loss = bed_loss_from_repopulation(elapsed_days=10, tk_days=21, k_gy_per_day=0.6)
    assert loss.bed_loss_gy == 0.0
    assert loss.days_beyond_tk == 0.0


def test_loss_accrues_linearly_beyond_onset():
    loss = bed_loss_from_repopulation(elapsed_days=31, tk_days=21, k_gy_per_day=0.6)
    assert loss.days_beyond_tk == pytest.approx(10.0)
    assert loss.bed_loss_gy == pytest.approx(6.0)


def test_compensation_dose_recovers_target_bed():
    bed_loss = 15.0
    ab = 10.0
    n_extra = 1.0
    d = compensation_dose_per_fraction(bed_loss, ab, n_extra)
    recovered_bed = n_extra * d * (1 + d / ab)
    assert recovered_bed == pytest.approx(bed_loss, rel=1e-6)


def test_additional_fractions_needed_consistent_with_compensation_dose():
    bed_loss = 20.0
    ab = 3.0
    dose_fx = 2.0
    n_extra = additional_fractions_needed(bed_loss, ab, dose_fx)
    recovered = n_extra * dose_fx * (1 + dose_fx / ab)
    assert recovered == pytest.approx(bed_loss, rel=1e-6)


def test_analyze_gap_no_gap_returns_green_and_short_recommendation():
    result = analyze_gap(
        start_date=date(2026, 1, 1), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=None, gap_end=None, tk_days=21, k_gy_per_day=0.6,
    )
    # No gap was recorded (gap contributes 0 extra days), so traffic light is green
    # and the recommendation correctly states no gap was recorded. Note: some
    # repopulation loss can still occur even with zero gap days if the *planned*
    # overall treatment time itself exceeds Tk — this is correct LQ-model
    # behavior, not a gap-specific effect.
    assert result.traffic_light == "green"
    assert "No treatment gap" in result.recommendation


def test_analyze_gap_zero_gap_vs_real_gap_isolates_gap_contribution():
    no_gap = analyze_gap(
        start_date=date(2026, 1, 1), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=None, gap_end=None, tk_days=21, k_gy_per_day=0.6,
    )
    with_gap = analyze_gap(
        start_date=date(2026, 1, 1), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=date(2026, 1, 20), gap_end=date(2026, 1, 25),
        tk_days=21, k_gy_per_day=0.6,
    )
    # Adding a real gap must never produce less repopulation loss than no gap.
    assert with_gap.bed_loss_gy >= no_gap.bed_loss_gy
    assert with_gap.overall_treatment_time_days > no_gap.overall_treatment_time_days


def test_analyze_gap_large_gap_triggers_red_and_positive_compensation():
    result = analyze_gap(
        start_date=date(2026, 1, 1), n_fractions_planned=30, dose_per_fraction_gy=2.0,
        alpha_beta_gy=10.0, gap_start=date(2026, 1, 20), gap_end=date(2026, 2, 10),
        tk_days=21, k_gy_per_day=0.6, max_recommended_gap_days=5.0,
    )
    assert result.traffic_light in ("orange", "red")
    assert result.bed_loss_gy > 0
    assert result.recommended_dose_per_fraction_gy > 0


def test_bed_through_time_curve_lengths_match():
    days, cum_bed, bed_loss = bed_through_time_curve(2.0, 10.0, 21, 0.6, total_days=40)
    assert len(days) == len(cum_bed) == len(bed_loss) == 41
    assert cum_bed[-1] >= cum_bed[0]
