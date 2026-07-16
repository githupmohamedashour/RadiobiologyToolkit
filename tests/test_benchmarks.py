"""Pytest wrapper for validation/benchmark_cases.py — runs every documented
benchmark case and fails loudly (with expected vs actual) on mismatch.

See validation/benchmark_cases.py module docstring for an explicit note on
the provenance of each case; this suite is a regression/consistency check,
not a substitute for institutional TPS cross-validation.
"""

from __future__ import annotations

import pytest

from validation.benchmark_cases import BENCHMARK_CASES, run_benchmark


@pytest.mark.parametrize("case", BENCHMARK_CASES, ids=[c.name for c in BENCHMARK_CASES])
def test_benchmark_case(case):
    results = run_benchmark(case)
    failures = {k: v for k, v in results.items() if not v["passed"]}
    assert not failures, f"{case.name}: {failures}"
