"""Data integrity tests for CSV reference databases in data/. These protect
against silent schema drift that would break page-level assumptions (e.g.
Module 3 reads organ_constraints.csv's dose_metric column to decide whether
to prompt for Dmean or Dmax)."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def organ_constraints_df():
    return pd.read_csv("data/organ_constraints.csv")


def test_organ_constraints_has_required_columns(organ_constraints_df):
    required = {"organ", "alpha_beta_gy", "tolerance_eqd2_gy", "dose_metric", "endpoint", "reference"}
    assert required.issubset(set(organ_constraints_df.columns))


def test_organ_constraints_dose_metric_is_mean_or_max(organ_constraints_df):
    assert set(organ_constraints_df["dose_metric"].unique()) <= {"Mean", "Max"}


def test_organ_constraints_no_missing_dose_metric(organ_constraints_df):
    assert organ_constraints_df["dose_metric"].notna().all()


def test_organ_constraints_positive_alpha_beta_and_tolerance(organ_constraints_df):
    assert (organ_constraints_df["alpha_beta_gy"] > 0).all()
    assert (organ_constraints_df["tolerance_eqd2_gy"] > 0).all()


def test_organ_constraints_serial_organs_use_max():
    df = pd.read_csv("data/organ_constraints.csv")
    serial_organs = ["Spinal Cord", "Brainstem", "Optic Chiasm", "Optic Nerve", "Brachial Plexus"]
    for organ in serial_organs:
        row = df[df["organ"] == organ].iloc[0]
        assert row["dose_metric"] == "Max", f"{organ} should default to Max (serial organ)"


def test_organ_constraints_parallel_organs_use_mean():
    df = pd.read_csv("data/organ_constraints.csv")
    parallel_organs = ["Lung", "Heart", "Kidney", "Parotid"]
    for organ in parallel_organs:
        row = df[df["organ"] == organ].iloc[0]
        assert row["dose_metric"] == "Mean", f"{organ} should default to Mean (parallel organ)"
