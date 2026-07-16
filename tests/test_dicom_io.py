"""Unit tests for calculations.dicom_io using synthetic in-memory DICOM
RT objects (see tests/conftest.py) so these tests run without external
sample data and are reproducible in CI."""

from __future__ import annotations

import io

import numpy as np
import pytest

from calculations.dicom_io import (
    load_rtdose, load_rtstruct, load_rtplan, rasterize_structure,
    dvh_from_dose_and_mask, compute_dvhs_from_dicom, DicomParsingError,
)


def test_load_rtdose_grid_shape_and_scaling(synthetic_rtdose_bytes):
    grid = load_rtdose(io.BytesIO(synthetic_rtdose_bytes))
    assert grid.array.shape == (5, 10, 10)
    # slice k should be uniformly 5*k Gy (500 raw * 0.01 scaling)
    for k in range(5):
        assert grid.array[k].mean() == pytest.approx(5.0 * k, rel=1e-6)
    assert grid.z_positions[0] == pytest.approx(0.0)
    assert grid.z_positions[-1] == pytest.approx(8.0)
    np.testing.assert_allclose(grid.spacing[:2], [2.0, 2.0])


def test_load_rtdose_rejects_wrong_modality(synthetic_rtstruct_bytes):
    with pytest.raises(DicomParsingError):
        load_rtdose(io.BytesIO(synthetic_rtstruct_bytes))


def test_load_rtstruct_parses_ptv(synthetic_rtstruct_bytes):
    structures = load_rtstruct(io.BytesIO(synthetic_rtstruct_bytes))
    assert "PTV" in structures
    assert len(structures["PTV"].contours) == 5  # one per z-slice


def test_rasterize_structure_matches_expected_square_area(synthetic_rtdose_bytes, synthetic_rtstruct_bytes):
    grid = load_rtdose(io.BytesIO(synthetic_rtdose_bytes))
    structures = load_rtstruct(io.BytesIO(synthetic_rtstruct_bytes))
    mask = rasterize_structure(structures["PTV"], grid)

    # Square spans x,y in [-4,4] mm; grid spans x,y in [-10,-10] to [8,8] with
    # 2 mm spacing (10 voxels/axis, covering -10..8). The 8x8mm square should
    # cover roughly (8/2)^2 = 16 voxels per slice (+/- boundary effects).
    voxels_per_slice = mask[0].sum()
    assert 9 <= voxels_per_slice <= 25
    # Every slice should have the same contour -> same voxel count
    for k in range(1, 5):
        assert mask[k].sum() == voxels_per_slice


def test_dvh_from_dose_and_mask_produces_valid_cumulative_curve(synthetic_rtdose_bytes, synthetic_rtstruct_bytes):
    grid = load_rtdose(io.BytesIO(synthetic_rtdose_bytes))
    structures = load_rtstruct(io.BytesIO(synthetic_rtstruct_bytes))
    mask = rasterize_structure(structures["PTV"], grid)
    curve = dvh_from_dose_and_mask(grid, mask, "PTV")
    assert curve.volume_pct[0] == pytest.approx(100.0, abs=1.0)
    assert curve.volume_pct[-1] <= curve.volume_pct[0]


def test_compute_dvhs_from_dicom_end_to_end(synthetic_rtdose_bytes, synthetic_rtstruct_bytes):
    curves = compute_dvhs_from_dicom(io.BytesIO(synthetic_rtdose_bytes), io.BytesIO(synthetic_rtstruct_bytes))
    assert "PTV" in curves
    assert curves["PTV"].dose_gy.max() <= 20.0 * 1.05  # max slice dose in fixture is 5*4=20 Gy (last slice)


def test_load_rtplan_extracts_fractionation(synthetic_rtplan_bytes):
    plan = load_rtplan(io.BytesIO(synthetic_rtplan_bytes))
    assert plan.n_fractions_planned == pytest.approx(25.0)
    assert plan.prescription_dose_gy == pytest.approx(50.0)
    assert plan.dose_per_fraction_gy == pytest.approx(2.0)
    assert "Beam1" in plan.beam_names


def test_load_rtplan_rejects_wrong_modality(synthetic_rtdose_bytes):
    with pytest.raises(DicomParsingError):
        load_rtplan(io.BytesIO(synthetic_rtdose_bytes))


def test_empty_structure_mask_yields_degenerate_curve(synthetic_rtdose_bytes, synthetic_rtstruct_bytes):
    grid = load_rtdose(io.BytesIO(synthetic_rtdose_bytes))
    mask = np.zeros_like(grid.array, dtype=bool)
    curve = dvh_from_dose_and_mask(grid, mask, "Empty")
    assert curve.volume_pct.sum() == 0.0
