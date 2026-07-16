"""Unit tests for calculations.bed.

Includes hard mathematical-identity checks (not literature citations) that
any correct LQ-model implementation must satisfy.
"""

from __future__ import annotations

import math

import pytest

from calculations.bed import (
    calculate_bed, bed_vs_dose_per_fraction, bed_vs_fractions,
    bed_alpha_beta_sensitivity, classify_bed_regimen, InvalidRadiobiologyInput,
)


def test_bed_known_value_2gy_x_30_ab10():
    # 60 Gy in 30# of 2 Gy, alpha/beta=10: BED = 60*(1+2/10) = 72 Gy10
    r = calculate_bed(30, 2.0, 10.0)
    assert r.total_dose_gy == pytest.approx(60.0)
    assert r.bed_gy == pytest.approx(72.0, rel=1e-9)


def test_bed_known_value_3gy_x_20_ab3():
    # 60 Gy in 20# of 3 Gy, alpha/beta=3: BED = 60*(1+3/3) = 120 Gy3
    r = calculate_bed(20, 3.0, 3.0)
    assert r.bed_gy == pytest.approx(120.0, rel=1e-9)


def test_bed_sbrt_lung_3x18_ab10():
    # 54 Gy in 3# of 18 Gy, alpha/beta=10: BED = 54*(1+18/10) = 151.2 Gy10
    r = calculate_bed(3, 18.0, 10.0)
    assert r.bed_gy == pytest.approx(151.2, rel=1e-9)


def test_bed_scales_linearly_with_total_dose_at_fixed_d():
    r1 = calculate_bed(10, 2.0, 10.0)
    r2 = calculate_bed(20, 2.0, 10.0)
    assert r2.bed_gy == pytest.approx(2 * r1.bed_gy, rel=1e-9)


def test_bed_monotonic_increasing_in_dose_per_fraction():
    d, bed = bed_vs_dose_per_fraction(20, 3.0, d_max_gy=10.0, points=50)
    assert all(b2 >= b1 for b1, b2 in zip(bed, bed[1:]))


def test_bed_monotonic_increasing_in_fractions():
    n, bed = bed_vs_fractions(2.0, 10.0, n_max=40, points=50)
    assert all(b2 >= b1 for b1, b2 in zip(bed, bed[1:]))


def test_bed_alpha_beta_sensitivity_decreasing_in_ab():
    # For fixed n,d, increasing alpha/beta must decrease BED (RBE factor shrinks).
    ab, bed = bed_alpha_beta_sensitivity(20, 3.0, ab_min=1.0, ab_max=15.0, points=50)
    assert all(b2 <= b1 for b1, b2 in zip(bed, bed[1:]))


@pytest.mark.parametrize("n,d,ab", [(0, 2.0, 3.0), (20, 0, 3.0), (20, 2.0, 0), (-5, 2.0, 3.0)])
def test_bed_rejects_nonpositive_inputs(n, d, ab):
    with pytest.raises(InvalidRadiobiologyInput):
        calculate_bed(n, d, ab)


def test_classify_bed_regimen_conventional_vs_ablative():
    conventional = classify_bed_regimen(2.0, 10.0)  # d/ab = 0.2
    ablative = classify_bed_regimen(18.0, 10.0)      # d/ab = 1.8
    assert "Conventional" in conventional or "hypofractionated" in conventional.lower()
    assert "Highly hypofractionated" in ablative or "ablative" in ablative.lower()


def test_bed_steps_are_nonempty_and_end_with_result():
    r = calculate_bed(20, 2.0, 10.0)
    assert len(r.steps) >= 3
    assert "72.00" in r.steps[-1] or f"{r.bed_gy:.2f}" in r.steps[-1]
