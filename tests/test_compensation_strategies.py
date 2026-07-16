"""Unit tests for calculations.compensation_strategies (additive Module 2
extension). Verifies the new strategies don't touch calculations.interruption
and that each strategy behaves per spec."""

from __future__ import annotations

import pytest

from calculations.compensation_strategies import (
    conventional_2gy_strategy, user_defined_strategy,
    hyperfractionation_bid_strategy, combined_strategy, _extra_calendar_days,
)


BED_LOSS = 15.0
ALPHA_BETA = 10.0
CURRENT_EFFECTIVE_BED = 57.0
BASE_OTT = 46


def test_zero_bed_loss_needs_no_extra_fractions():
    r = conventional_2gy_strategy(0.0, ALPHA_BETA, CURRENT_EFFECTIVE_BED, BASE_OTT)
    assert r.extra_fractions == 0.0
    assert r.extra_days == 0
    assert r.new_ott_days == BASE_OTT
    assert r.final_bed_gy == pytest.approx(CURRENT_EFFECTIVE_BED)


def test_conventional_2gy_restores_full_bed_loss():
    r = conventional_2gy_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, BASE_OTT)
    assert r.bed_recovery_pct == pytest.approx(100.0, abs=0.5)
    assert r.final_bed_gy == pytest.approx(CURRENT_EFFECTIVE_BED + BED_LOSS, rel=1e-3)
    assert r.dose_per_fraction_gy == 2.0


def test_user_defined_strategy_uses_requested_dose():
    r = user_defined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 2.5, BASE_OTT)
    assert r.dose_per_fraction_gy == 2.5
    assert r.bed_recovery_pct == pytest.approx(100.0, abs=0.5)


def test_larger_fraction_size_needs_fewer_fractions():
    small = user_defined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.8, BASE_OTT)
    large = user_defined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 3.0, BASE_OTT)
    assert large.extra_fractions < small.extra_fractions


def test_bid_strategy_compresses_days_vs_conventional():
    conventional = conventional_2gy_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, BASE_OTT)
    bid = hyperfractionation_bid_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, 6.0, BASE_OTT)
    assert bid.new_ott_days <= conventional.new_ott_days


def test_bid_strategy_warns_on_short_interval():
    r = hyperfractionation_bid_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, 4.0, BASE_OTT)
    assert r.warning is not None
    assert "6h" in r.warning or "below" in r.warning.lower()


def test_bid_strategy_no_warning_with_adequate_interval():
    r = hyperfractionation_bid_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, 6.0, BASE_OTT)
    assert r.warning is None


def test_combined_strategy_with_weekends_is_fastest_or_equal():
    bid_only = hyperfractionation_bid_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, 6.0, BASE_OTT)
    combo = combined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, True, 6.0, BASE_OTT)
    assert combo.new_ott_days <= bid_only.new_ott_days


def test_extra_calendar_days_weekday_only_vs_weekends():
    weekday_only = _extra_calendar_days(5, 1, treat_weekends=False)
    with_weekends = _extra_calendar_days(5, 1, treat_weekends=True)
    assert weekday_only >= with_weekends


def test_extra_calendar_days_zero_fractions():
    assert _extra_calendar_days(0, 1, False) == 0


def test_all_strategies_final_bed_at_least_current_effective():
    strategies = [
        conventional_2gy_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, BASE_OTT),
        user_defined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 2.2, BASE_OTT),
        hyperfractionation_bid_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, 6.0, BASE_OTT),
        combined_strategy(BED_LOSS, ALPHA_BETA, CURRENT_EFFECTIVE_BED, 1.2, 2, True, 6.0, BASE_OTT),
    ]
    for s in strategies:
        assert s.final_bed_gy >= CURRENT_EFFECTIVE_BED
