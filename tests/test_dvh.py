"""Unit tests for calculations.dvh (text/CSV DVH parsing and metrics)."""

from __future__ import annotations

import numpy as np
import pytest

from calculations.dvh import (
    parse_dvh_file, interpolate_volume_at_dose, interpolate_dose_at_volume,
    compute_dvh_metrics, DVHCurve, constraint_status,
)

WIDE_CSV = (
    "Dose,PTV,Rectum\n"
    "0,100,100\n"
    "10,95,80\n"
    "20,80,50\n"
    "30,50,20\n"
    "40,10,5\n"
    "50,0,0\n"
)

LONG_CSV = (
    "Structure,Dose,Volume\n"
    "PTV,0,100\nPTV,10,95\nPTV,20,80\nPTV,30,50\nPTV,40,10\nPTV,50,0\n"
    "Rectum,0,100\nRectum,10,80\nRectum,20,50\nRectum,30,20\nRectum,40,5\nRectum,50,0\n"
)


def test_parse_wide_format_detects_both_structures():
    curves = parse_dvh_file(WIDE_CSV.encode(), "test.csv")
    assert set(curves.keys()) == {"PTV", "Rectum"}
    assert curves["PTV"].volume_pct[0] == pytest.approx(100.0)


def test_parse_long_format_detects_both_structures():
    curves = parse_dvh_file(LONG_CSV.encode(), "test.csv")
    assert set(curves.keys()) == {"PTV", "Rectum"}
    assert curves["Rectum"].volume_pct[0] == pytest.approx(100.0)


def test_wide_and_long_formats_agree_for_same_data():
    wide = parse_dvh_file(WIDE_CSV.encode(), "w.csv")["PTV"]
    long_ = parse_dvh_file(LONG_CSV.encode(), "l.csv")["PTV"]
    np.testing.assert_allclose(wide.dose_gy, long_.dose_gy)
    np.testing.assert_allclose(wide.volume_pct, long_.volume_pct)


def test_interpolate_volume_at_dose_matches_known_points():
    curve = parse_dvh_file(WIDE_CSV.encode(), "t.csv")["PTV"]
    assert interpolate_volume_at_dose(curve, 20) == pytest.approx(80.0)
    assert interpolate_volume_at_dose(curve, 0) == pytest.approx(100.0)
    assert interpolate_volume_at_dose(curve, 100) == pytest.approx(0.0)  # beyond range


def test_interpolate_dose_at_volume_matches_known_points():
    curve = parse_dvh_file(WIDE_CSV.encode(), "t.csv")["PTV"]
    assert interpolate_dose_at_volume(curve, 80) == pytest.approx(20.0, abs=0.5)


def test_compute_dvh_metrics_mean_within_bounds():
    curve = parse_dvh_file(WIDE_CSV.encode(), "t.csv")["PTV"]
    m = compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25)
    assert 0 <= m.mean_dose_gy <= m.max_dose_gy
    assert m.max_dose_gy == pytest.approx(50.0)
    assert m.bed_gy >= 0
    assert m.eqd2_gy >= 0


def test_compute_dvh_metrics_v_metrics_monotonic_decreasing():
    curve = parse_dvh_file(WIDE_CSV.encode(), "t.csv")["PTV"]
    m = compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25)
    assert m.v5 >= m.v10 >= m.v20 >= m.v30 >= m.v40 >= m.v50


def test_empty_or_degenerate_curve_does_not_crash():
    curve = DVHCurve(structure="Empty", dose_gy=np.array([0.0, 1.0]), volume_pct=np.array([0.0, 0.0]))
    m = compute_dvh_metrics(curve, alpha_beta_gy=3.0, n_fractions=25)
    assert m.mean_dose_gy >= 0


def test_constraint_status_pass_when_at_or_below_tolerance():
    assert constraint_status(40.0, 50.0) == "PASS"
    assert constraint_status(50.0, 50.0) == "PASS"


def test_constraint_status_fail_when_above_tolerance():
    assert constraint_status(50.01, 50.0) == "FAIL"
    assert constraint_status(100.0, 50.0) == "FAIL"
