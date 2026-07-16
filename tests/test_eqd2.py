"""Unit tests for calculations.eqd2, including the fundamental identity that
EQD2 must equal the total physical dose whenever the dose per fraction is
already 2 Gy (true regardless of alpha/beta) — a hard mathematical
constraint any correct implementation must satisfy."""

from __future__ import annotations

import pytest

from calculations.eqd2 import calculate_eqd2, eqd2_from_bed, bed_from_eqd2, compare_schedules
from calculations.bed import InvalidRadiobiologyInput


@pytest.mark.parametrize("ab", [1.0, 2.0, 3.0, 3.5, 10.0, 20.0])
def test_eqd2_equals_total_dose_at_2gy_per_fraction(ab):
    r = calculate_eqd2(15, 2.0, ab)
    assert r.eqd2_gy == pytest.approx(30.0, rel=1e-9)


def test_eqd2_known_value_3gy_x_20_ab3():
    # BED=120 Gy3 -> EQD2 = 120/(1+2/3) = 72 Gy
    r = calculate_eqd2(20, 3.0, 3.0)
    assert r.eqd2_gy == pytest.approx(72.0, rel=1e-6)


def test_eqd2_from_bed_matches_calculate_eqd2():
    r = calculate_eqd2(20, 3.0, 3.0)
    direct = eqd2_from_bed(r.bed_gy, 3.0)
    assert direct == pytest.approx(r.eqd2_gy, rel=1e-9)


def test_eqd2_rejects_invalid_alpha_beta():
    with pytest.raises(InvalidRadiobiologyInput):
        eqd2_from_bed(100.0, 0.0)


def test_eqd2_hypofractionated_exceeds_conventional_for_low_ab_tumor():
    # For a low alpha/beta tumor (prostate-like, ab=1.5), a hypofractionated
    # schedule delivering the same total dose should yield a HIGHER EQD2
    # than a conventional 2 Gy/# schedule (classic rationale for prostate
    # hypofractionation).
    conventional = calculate_eqd2(37, 2.0, 1.5)   # 74 Gy conventional
    hypofractionated = calculate_eqd2(20, 3.0, 1.5)  # 60 Gy in fewer, larger fractions
    # Not a strict total-dose match, so just check hypofractionation is more
    # efficient per Gy delivered:
    assert hypofractionated.eqd2_gy / hypofractionated.total_dose_gy > 1.0
    assert conventional.eqd2_gy / conventional.total_dose_gy == pytest.approx(1.0, rel=1e-9)


def test_compare_schedules_returns_one_result_per_schedule():
    schedules = [
        {"name": "A", "n_fractions": 30, "dose_per_fraction_gy": 2.0, "alpha_beta_gy": 10.0},
        {"name": "B", "n_fractions": 20, "dose_per_fraction_gy": 2.75, "alpha_beta_gy": 10.0},
        {"name": "C", "n_fractions": 5, "dose_per_fraction_gy": 7.25, "alpha_beta_gy": 10.0},
    ]
    results = compare_schedules(schedules)
    assert len(results) == 3
    # All EQD2s should be positive and finite
    assert all(r.eqd2_gy > 0 for r in results)


@pytest.mark.parametrize("ab", [1.0, 2.0, 3.0, 10.0, 20.0])
def test_bed_from_eqd2_is_true_inverse_of_eqd2_from_bed(ab):
    original_bed = 123.45
    eqd2 = eqd2_from_bed(original_bed, ab)
    recovered_bed = bed_from_eqd2(eqd2, ab)
    assert recovered_bed == pytest.approx(original_bed, rel=1e-9)


def test_bed_from_eqd2_known_value():
    # EQD2=50 Gy, ab=2: BED = 50*(1+2/2) = 100 Gy2
    assert bed_from_eqd2(50.0, 2.0) == pytest.approx(100.0, rel=1e-9)


def test_bed_from_eqd2_rejects_invalid_alpha_beta():
    with pytest.raises(InvalidRadiobiologyInput):
        bed_from_eqd2(50.0, 0.0)
