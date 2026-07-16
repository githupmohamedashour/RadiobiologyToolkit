"""
DICOM RT I/O: RTDOSE, RTSTRUCT, RTPLAN parsing and voxel-based DVH computation.

This module converts real clinical/exported DICOM-RT objects into the same
DVHCurve representation used throughout calculations/dvh.py, so every
downstream metric, TCP/NTCP, and reporting function works unchanged whether
the DVH originated from a TPS text export or was voxel-computed here.

Explicitly documented limitations (read before clinical use):
  * Structure rasterization uses even-odd (XOR) point-in-polygon filling
    across all contour rings on a given slice. This correctly handles the
    common "outer ring + hole ring" case but does not implement full DICOM
    boolean island/hole nesting logic for pathological multi-island ROIs.
  * The dose grid is assumed axis-aligned in the patient coordinate system
    (no gantry/couch-tilted dose grids), which holds for the large majority
    of clinical RTDOSE exports.
  * Structure contours are matched to dose-grid slices by nearest z-position;
    no interpolation is performed between CT slices.
  * This is a research/educational voxelizer, not a substitute for a TPS's
    validated DVH engine. Cross-check against the TPS DVH before clinical use.

Reference: DICOM PS3.3 C.8.8 (RT Dose, RT Structure Set, RT Plan modules).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import BinaryIO, Dict, List, Optional, Union

import numpy as np
import pydicom
from matplotlib.path import Path as MplPath

from calculations.dvh import DVHCurve


class DicomParsingError(ValueError):
    """Raised when a required DICOM element is missing or malformed."""


# --------------------------------------------------------------------------
# RTDOSE
# --------------------------------------------------------------------------

@dataclass
class DoseGrid:
    array: np.ndarray        # (nz, ny, nx) dose in Gy
    origin: np.ndarray       # (x, y, z) mm of voxel [0,0,0]
    spacing: np.ndarray      # (dx, dy, dz) mm
    z_positions: np.ndarray  # z (mm) of each slice, length nz


def load_rtdose(source: Union[str, BinaryIO]) -> DoseGrid:
    """Parse an RTDOSE file into a 3D dose grid in Gy."""
    ds = pydicom.dcmread(source)
    if ds.Modality != "RTDOSE":
        raise DicomParsingError(f"Expected RTDOSE, got Modality={ds.Modality!r}")

    scaling = float(ds.DoseGridScaling)
    units = getattr(ds, "DoseUnits", "GY")
    arr = ds.pixel_array.astype(np.float64) * scaling
    if units == "CGY":
        arr = arr / 100.0

    origin = np.array(ds.ImagePositionPatient, dtype=float)
    row_spacing, col_spacing = (float(v) for v in ds.PixelSpacing)  # [row(dy), col(dx)]

    if hasattr(ds, "GridFrameOffsetVector") and len(ds.GridFrameOffsetVector) == arr.shape[0]:
        offsets = np.array(ds.GridFrameOffsetVector, dtype=float)
    else:
        offsets = np.arange(arr.shape[0]) * float(getattr(ds, "SliceThickness", 1.0))
    z_positions = origin[2] + offsets
    dz = float(np.mean(np.diff(z_positions))) if len(z_positions) > 1 else 1.0

    return DoseGrid(
        array=arr,
        origin=origin,
        spacing=np.array([col_spacing, row_spacing, dz]),
        z_positions=z_positions,
    )


# --------------------------------------------------------------------------
# RTSTRUCT
# --------------------------------------------------------------------------

@dataclass
class StructureContours:
    name: str
    roi_number: int
    contours: Dict[float, List[np.ndarray]] = field(default_factory=dict)  # z(mm) -> [Nx2 polygons]


def load_rtstruct(source: Union[str, BinaryIO]) -> Dict[str, StructureContours]:
    """Parse an RTSTRUCT file into {structure_name: StructureContours}."""
    ds = pydicom.dcmread(source)
    if ds.Modality != "RTSTRUCT":
        raise DicomParsingError(f"Expected RTSTRUCT, got Modality={ds.Modality!r}")

    roi_names = {int(roi.ROINumber): str(roi.ROIName) for roi in ds.StructureSetROISequence}
    structures: Dict[str, StructureContours] = {}

    for roi_contour in getattr(ds, "ROIContourSequence", []):
        roi_number = int(roi_contour.ReferencedROINumber)
        name = roi_names.get(roi_number, f"ROI_{roi_number}")
        struct = StructureContours(name=name, roi_number=roi_number)
        for c in getattr(roi_contour, "ContourSequence", []):
            pts = np.array(c.ContourData, dtype=float).reshape(-1, 3)
            z = round(float(pts[0, 2]), 2)
            struct.contours.setdefault(z, []).append(pts[:, :2])
        structures[name] = struct

    return structures


def rasterize_structure(structure: StructureContours, grid: DoseGrid) -> np.ndarray:
    """Rasterize a structure's contours onto the RTDOSE grid. Returns a
    boolean mask of shape (nz, ny, nx), True where inside the structure."""
    nz, ny, nx = grid.array.shape
    mask = np.zeros((nz, ny, nx), dtype=bool)
    if not structure.contours:
        return mask

    xs = grid.origin[0] + np.arange(nx) * grid.spacing[0]
    ys = grid.origin[1] + np.arange(ny) * grid.spacing[1]
    xx, yy = np.meshgrid(xs, ys)
    grid_points = np.column_stack([xx.ravel(), yy.ravel()])

    contour_zs = np.array(sorted(structure.contours.keys()))
    half_slice = max(grid.spacing[2] / 1.5, 0.1) if grid.spacing[2] else 5.0

    for iz, z in enumerate(grid.z_positions):
        idx = int(np.argmin(np.abs(contour_zs - z)))
        closest_z = contour_zs[idx]
        if abs(closest_z - z) > half_slice:
            continue
        slice_mask = np.zeros(ny * nx, dtype=bool)
        for poly in structure.contours[closest_z]:
            if len(poly) < 3:
                continue
            inside = MplPath(poly).contains_points(grid_points)
            slice_mask ^= inside  # even-odd rule: handles outer ring + hole ring
        mask[iz] = slice_mask.reshape(ny, nx)

    return mask


def dvh_from_dose_and_mask(dose_grid: DoseGrid, mask: np.ndarray, structure_name: str, n_bins: int = 200) -> DVHCurve:
    """Compute a cumulative DVH curve from a dose grid and a structure mask."""
    doses = dose_grid.array[mask]
    if doses.size == 0:
        return DVHCurve(structure=structure_name, dose_gy=np.array([0.0, 1.0]), volume_pct=np.array([0.0, 0.0]))

    d_max = float(doses.max())
    bin_edges = np.linspace(0.0, max(d_max, 0.01) * 1.02, n_bins)
    counts, edges = np.histogram(doses, bins=bin_edges)
    cumulative = np.cumsum(counts[::-1])[::-1]
    volume_pct = cumulative / doses.size * 100.0
    return DVHCurve(structure=structure_name, dose_gy=edges[:-1], volume_pct=volume_pct)


def compute_dvhs_from_dicom(
    rtdose_source: Union[str, BinaryIO],
    rtstruct_source: Union[str, BinaryIO],
    structure_names: Optional[List[str]] = None,
) -> Dict[str, DVHCurve]:
    """End-to-end: RTDOSE + RTSTRUCT -> {structure_name: DVHCurve}."""
    grid = load_rtdose(rtdose_source)
    structures = load_rtstruct(rtstruct_source)
    names = structure_names or list(structures.keys())

    curves: Dict[str, DVHCurve] = {}
    for name in names:
        if name not in structures:
            continue
        mask = rasterize_structure(structures[name], grid)
        if not mask.any():
            continue
        curves[name] = dvh_from_dose_and_mask(grid, mask, name)
    return curves


# --------------------------------------------------------------------------
# RTPLAN
# --------------------------------------------------------------------------

@dataclass
class PlanFractionation:
    n_fractions_planned: Optional[float]
    dose_per_fraction_gy: Optional[float]
    prescription_dose_gy: Optional[float]
    beam_names: List[str] = field(default_factory=list)


def load_rtplan(source: Union[str, BinaryIO]) -> PlanFractionation:
    """Extract fractionation and prescription info from an RTPLAN file."""
    ds = pydicom.dcmread(source)
    if ds.Modality != "RTPLAN":
        raise DicomParsingError(f"Expected RTPLAN, got Modality={ds.Modality!r}")

    n_fx: Optional[float] = None
    rx_dose: Optional[float] = None

    fg_seq = getattr(ds, "FractionGroupSequence", [])
    if fg_seq:
        fg = fg_seq[0]
        n_fx = float(getattr(fg, "NumberOfFractionsPlanned", 0)) or None

    for dr in getattr(ds, "DoseReferenceSequence", []):
        if hasattr(dr, "TargetPrescriptionDose"):
            rx_dose = float(dr.TargetPrescriptionDose)
            break

    dose_per_fx = (rx_dose / n_fx) if (rx_dose and n_fx) else None
    beam_names = [str(getattr(b, "BeamName", b.BeamNumber)) for b in getattr(ds, "BeamSequence", [])]

    return PlanFractionation(
        n_fractions_planned=n_fx,
        dose_per_fraction_gy=dose_per_fx,
        prescription_dose_gy=rx_dose,
        beam_names=beam_names,
    )
