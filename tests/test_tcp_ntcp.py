"""Unit tests for calculations.tcp and calculations.ntcp."""

from __future__ import annotations

import numpy as np
import pytest

from calculations.tcp import tcp_logistic, tcp_curve, eud
from calculations.ntcp import ntcp_lkb, ntcp_curve, LKBParameters, DEFAULT_LKB_PARAMS


def test_tcp_at_tcd50_equals_half():
    # By definition, TCP(TCD50) = 1/(1+1) = 0.5
    tcp = tcp_logistic(dose_gy=65.0, tcd50_gy=65.0, gamma50=1.8)
    assert tcp == pytest.approx(0.5, rel=1e-9)


def test_tcp_zero_dose_or_zero_tcd50_returns_zero():
    assert tcp_logistic(0.0, 65.0, 1.8) == 0.0
    assert tcp_logistic(65.0, 0.0, 1.8) == 0.0


def test_tcp_monotonic_increasing_with_dose():
    d, tcp = tcp_curve(65.0, 1.8, d_max_gy=100.0, points=100)
    assert all(t2 >= t1 for t1, t2 in zip(tcp, tcp[1:]))
    assert tcp[0] < 0.5 < tcp[-1]


def test_eud_uniform_dose_equals_dose():
    # If every voxel receives the same dose, EUD must equal that dose for any a.
    doses = np.full(10, 50.0)
    volumes = np.ones(10)
    for a in (-10, -1, 0.5, 1, 2, 10):
        assert eud(doses, volumes, a) == pytest.approx(50.0, rel=1e-6)


def test_eud_rejects_zero_exponent():
    with pytest.raises(ValueError):
        eud(np.array([1.0, 2.0]), np.array([1.0, 1.0]), a=0)


def test_ntcp_at_td50_equals_half():
    params = LKBParameters(td50_1_gy=50.0, m=0.15, n=0.5)
    ntcp = ntcp_lkb(eud_gy=50.0, params=params)
    assert ntcp == pytest.approx(0.5, rel=1e-6)


def test_ntcp_monotonic_increasing_with_dose():
    params = DEFAULT_LKB_PARAMS["Lung"]
    d, ntcp = ntcp_curve(params, d_max_gy=100.0, points=100)
    assert all(n2 >= n1 for n1, n2 in zip(ntcp, ntcp[1:]))


def test_ntcp_bounded_between_0_and_1():
    params = DEFAULT_LKB_PARAMS["Spinal Cord"]
    d, ntcp = ntcp_curve(params, d_max_gy=150.0, points=200)
    assert np.all(ntcp >= 0.0) and np.all(ntcp <= 1.0)


def test_all_default_lkb_organs_have_positive_parameters():
    for name, params in DEFAULT_LKB_PARAMS.items():
        assert params.td50_1_gy > 0, name
        assert params.m > 0, name
