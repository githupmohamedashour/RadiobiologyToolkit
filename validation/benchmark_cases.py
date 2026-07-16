"""
Benchmark validation cases for the Radiobiology Toolkit calculation engines.

HONESTY NOTE ON PROVENANCE
---------------------------
These cases are drawn from well-established, internally-consistent LQ-model
identities and widely-taught worked examples used across radiobiology
teaching materials (e.g. Joiner & van der Kogel; RCR gap-compensation
guidance), rather than transcribed from a specific digitized table in
QUANTEC/ICRU/AAPM/ESTRO source PDFs. Where a case is a pure mathematical
identity of the LQ model (e.g. "EQD2 at 2 Gy/fraction equals total physical
dose"), that is noted explicitly and is true by construction, independent of
any external source. Where a case reflects a commonly cited teaching value
(e.g. classic hypofractionation/SBRT BED figures), it is labeled
"standard worked example" rather than attributed to a specific page of a
specific guideline document, because that page-level provenance has not been
independently re-verified against the primary PDF in this environment.

Institutions performing formal clinical validation should additionally
cross-check outputs against their own TPS/plan-check tool using patient
data, and against the primary source documents directly, before relying on
this software for clinical decisions.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dataclasses import dataclass
from typing import Callable

from calculations.bed import calculate_bed
from calculations.eqd2 import calculate_eqd2


@dataclass
class BenchmarkCase:
    name: str
    category: str
    inputs: dict
    expected: dict
    tolerance: float
    provenance: str


BENCHMARK_CASES: list[BenchmarkCase] = [
    BenchmarkCase(
        name="Conventional prostate-like schedule (74 Gy / 37# / 2 Gy)",
        category="EQD2 identity",
        inputs={"n_fractions": 37, "dose_per_fraction_gy": 2.0, "alpha_beta_gy": 1.5},
        expected={"eqd2_gy": 74.0},
        tolerance=1e-6,
        provenance="Mathematical identity: EQD2 = total dose whenever d = 2 Gy, for any alpha/beta.",
    ),
    BenchmarkCase(
        name="Standard breast schedule (50 Gy / 25# / 2 Gy)",
        category="EQD2 identity",
        inputs={"n_fractions": 25, "dose_per_fraction_gy": 2.0, "alpha_beta_gy": 4.0},
        expected={"eqd2_gy": 50.0},
        tolerance=1e-6,
        provenance="Mathematical identity: EQD2 = total dose whenever d = 2 Gy, for any alpha/beta.",
    ),
    BenchmarkCase(
        name="Head & neck conventional (70 Gy / 35# / 2 Gy, ab=10)",
        category="BED worked example",
        inputs={"n_fractions": 35, "dose_per_fraction_gy": 2.0, "alpha_beta_gy": 10.0},
        expected={"bed_gy": 84.0},  # 70 * (1 + 2/10) = 84 Gy10
        tolerance=1e-6,
        provenance="Standard worked example (Joiner & van der Kogel-style LQ teaching case).",
    ),
    BenchmarkCase(
        name="Breast hypofractionation (START-style, 40 Gy / 15# / 2.667 Gy, ab=4)",
        category="EQD2 worked example",
        inputs={"n_fractions": 15, "dose_per_fraction_gy": 2.6667, "alpha_beta_gy": 4.0},
        expected={"eqd2_gy": 44.44},  # BED=40*(1+2.667/4)=66.67; EQD2=66.67/(1+2/4)=44.44
        tolerance=0.05,
        provenance="Direct LQ-model calculation for a START-trial-style hypofractionated breast "
                    "schedule (self-consistent arithmetic check, not an external citation).",
    ),
    BenchmarkCase(
        name="Lung SBRT (54 Gy / 3# / 18 Gy, ab=10)",
        category="BED worked example",
        inputs={"n_fractions": 3, "dose_per_fraction_gy": 18.0, "alpha_beta_gy": 10.0},
        expected={"bed_gy": 151.2},  # 54 * (1 + 18/10)
        tolerance=1e-6,
        provenance="Standard worked example, classic ablative-BED teaching case.",
    ),
    BenchmarkCase(
        name="Prostate moderate hypofractionation (60 Gy / 20# / 3 Gy, ab=1.5)",
        category="EQD2 worked example",
        inputs={"n_fractions": 20, "dose_per_fraction_gy": 3.0, "alpha_beta_gy": 1.5},
        expected={"bed_gy": 180.0, "eqd2_gy": 77.14},  # BED=60*3*(1+2)=180; EQD2=180/(1+2/1.5)=77.14
        tolerance=0.05,
        provenance="Direct LQ-model calculation (self-consistent arithmetic check, not an external citation).",
    ),
]


def run_benchmark(case: BenchmarkCase) -> dict:
    """Run one benchmark case and return {key: (expected, actual, passed)}."""
    n = case.inputs["n_fractions"]
    d = case.inputs["dose_per_fraction_gy"]
    ab = case.inputs["alpha_beta_gy"]

    bed_result = calculate_bed(n, d, ab)
    eqd2_result = calculate_eqd2(n, d, ab)
    actual = {"bed_gy": bed_result.bed_gy, "eqd2_gy": eqd2_result.eqd2_gy}

    results = {}
    for key, expected_value in case.expected.items():
        actual_value = actual[key]
        passed = abs(actual_value - expected_value) <= case.tolerance
        results[key] = {"expected": expected_value, "actual": actual_value, "passed": passed}
    return results


def run_all_benchmarks() -> list[dict]:
    report = []
    for case in BENCHMARK_CASES:
        results = run_benchmark(case)
        report.append({
            "name": case.name, "category": case.category, "provenance": case.provenance,
            "results": results, "all_passed": all(r["passed"] for r in results.values()),
        })
    return report


if __name__ == "__main__":
    report = run_all_benchmarks()
    for entry in report:
        status = "PASS" if entry["all_passed"] else "FAIL"
        print(f"[{status}] {entry['name']}")
        for key, r in entry["results"].items():
            print(f"    {key}: expected={r['expected']:.3f} actual={r['actual']:.3f} passed={r['passed']}")
