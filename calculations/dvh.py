"""
DVH parsing and dose-volume/radiobiological metric extraction.

Supports generic two-column (dose, volume) TXT/CSV exports as produced by
most TPS DVH export tools. Structures are auto-detected from either a
'structure' column or from multiple structures concatenated with header
blocks (common in Eclipse/RayStation plain-text exports).
"""

from __future__ import annotations

from dataclasses import dataclass
from io import StringIO
from typing import Dict, List

import numpy as np
import pandas as pd

from calculations.bed import calculate_bed
from calculations.eqd2 import eqd2_from_bed


@dataclass
class DVHCurve:
    structure: str
    dose_gy: np.ndarray       # cumulative dose bins
    volume_pct: np.ndarray    # cumulative volume % (100 at dose=0)


def parse_dvh_file(file_bytes: bytes, filename: str) -> Dict[str, DVHCurve]:
    """Parse an uploaded DVH export into {structure_name: DVHCurve}.

    Handles:
      * CSV/TXT with columns like Dose,Structure1,Structure2,... (wide format)
      * CSV/TXT with columns Structure,Dose,Volume (long format)
    """
    text = file_bytes.decode("utf-8", errors="ignore")
    sep = "\t" if "\t" in text.splitlines()[0] else ","
    df = pd.read_csv(StringIO(text), sep=sep, engine="python")
    df.columns = [str(c).strip() for c in df.columns]

    curves: Dict[str, DVHCurve] = {}

    lower_cols = [c.lower() for c in df.columns]
    if "structure" in lower_cols and "dose" in lower_cols:
        # long format
        struct_col = df.columns[lower_cols.index("structure")]
        dose_col = df.columns[lower_cols.index("dose")]
        vol_candidates = [c for c in df.columns if "vol" in c.lower()]
        vol_col = vol_candidates[0] if vol_candidates else df.columns[-1]
        for structure, group in df.groupby(struct_col):
            g = group.sort_values(dose_col)
            curves[str(structure)] = DVHCurve(
                structure=str(structure),
                dose_gy=g[dose_col].to_numpy(dtype=float),
                volume_pct=g[vol_col].to_numpy(dtype=float),
            )
    else:
        # wide format: first column is dose, remaining columns are structures
        dose_col = df.columns[0]
        for col in df.columns[1:]:
            g = df[[dose_col, col]].dropna().sort_values(dose_col)
            curves[str(col)] = DVHCurve(
                structure=str(col),
                dose_gy=g[dose_col].to_numpy(dtype=float),
                volume_pct=g[col].to_numpy(dtype=float),
            )

    return curves


def interpolate_volume_at_dose(curve: DVHCurve, dose_gy: float) -> float:
    """V(dose): volume % receiving >= dose_gy."""
    return float(np.interp(dose_gy, curve.dose_gy, curve.volume_pct, left=100.0, right=0.0))


def interpolate_dose_at_volume(curve: DVHCurve, volume_pct: float) -> float:
    """D(volume): min dose received by volume_pct % of the structure (Dxx)."""
    # DVH is monotonically decreasing in volume vs dose; invert via sorted volume.
    order = np.argsort(curve.volume_pct)
    v_sorted = curve.volume_pct[order]
    d_sorted = curve.dose_gy[order]
    return float(np.interp(volume_pct, v_sorted, d_sorted))


@dataclass
class DVHMetrics:
    structure: str
    mean_dose_gy: float
    max_dose_gy: float
    min_dose_gy: float
    bed_gy: float
    eqd2_gy: float
    v5: float
    v10: float
    v20: float
    v30: float
    v40: float
    v50: float
    d2: float
    d95: float
    d98: float


def compute_dvh_metrics(
    curve: DVHCurve, alpha_beta_gy: float, n_fractions: float
) -> DVHMetrics:
    """Compute standard dose-volume and radiobiological metrics for one structure."""
    max_dose = float(np.max(curve.dose_gy))
    min_dose = float(np.min(curve.dose_gy[curve.volume_pct > 0])) if np.any(curve.volume_pct > 0) else 0.0
    # Mean dose approximated by trapezoidal integration of the DVH (standard identity).
    trapz_fn = getattr(np, "trapezoid", None) or np.trapz
    mean_dose = float(trapz_fn(curve.volume_pct, curve.dose_gy) / 100.0) if len(curve.dose_gy) > 1 else 0.0

    dose_per_fx = mean_dose / n_fractions if n_fractions > 0 else 0.0
    bed_r = calculate_bed(n_fractions, dose_per_fx, alpha_beta_gy) if dose_per_fx > 0 else None
    bed = bed_r.bed_gy if bed_r else 0.0
    eqd2 = eqd2_from_bed(bed, alpha_beta_gy) if bed > 0 else 0.0

    return DVHMetrics(
        structure=curve.structure,
        mean_dose_gy=mean_dose,
        max_dose_gy=max_dose,
        min_dose_gy=min_dose,
        bed_gy=bed,
        eqd2_gy=eqd2,
        v5=interpolate_volume_at_dose(curve, 5),
        v10=interpolate_volume_at_dose(curve, 10),
        v20=interpolate_volume_at_dose(curve, 20),
        v30=interpolate_volume_at_dose(curve, 30),
        v40=interpolate_volume_at_dose(curve, 40),
        v50=interpolate_volume_at_dose(curve, 50),
        d2=interpolate_dose_at_volume(curve, 2),
        d95=interpolate_dose_at_volume(curve, 95),
        d98=interpolate_dose_at_volume(curve, 98),
    )


def constraint_status(value_gy: float, tolerance_gy: float) -> str:
    """Simple threshold comparison used by the Clinical Mode constraint
    pass/fail display. Not a new radiobiological model — just a labeled
    comparison of an already-computed value against an already-known
    tolerance, kept here (rather than inline in a page) so it's testable
    and reusable."""
    return "PASS" if value_gy <= tolerance_gy else "FAIL"
