"""Module 1 — Fractionation Tools: BED / EQD2 calculators, schedule
comparison, and interactive LQ-model sensitivity graphs."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card
from components.responsive import section, visible_in_mode, is_clinical, clinical_summary_card
from components.patient_info import patient_info_card, patient_info_dict
from components.latex_renderer import render_steps
from components.charts import line_chart, dual_axis_chart, surface_3d_chart, grouped_bar_chart
from components.alerts import clinical_alert
from components.export_toolbar import export_and_reset_toolbar
from calculations.bed import (
    calculate_bed, bed_vs_dose_per_fraction, bed_vs_fractions,
    classify_bed_regimen, InvalidRadiobiologyInput,
)
from calculations.eqd2 import calculate_eqd2, eqd2_vs_dose_per_fraction

st.set_page_config(page_title="Fractionation Tools", page_icon="🎯", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("Fractionation Tools", "BED & EQD2 calculators with unlimited schedule comparison", badge="MODULE 1")

patient = patient_info_card()

if "schedules" not in st.session_state:
    st.session_state["schedules"] = [
        {"name": "Schedule 1", "n_fractions": 20.0, "dose_per_fraction_gy": 2.75, "alpha_beta_gy": 3.0},
    ]

with card("Calculation Inputs"):
    c1, c2, c3 = st.columns(3)
    with c1:
        n_fx = st.number_input("Number of fractions (n)", min_value=1.0, value=20.0, step=1.0)
    with c2:
        dose_fx = st.number_input("Dose per fraction (d, Gy)", min_value=0.01, value=2.75, step=0.05, format="%.2f")
    with c3:
        alpha_beta = st.number_input("Alpha/Beta (Gy)", min_value=0.1, value=3.0, step=0.1, format="%.1f")

try:
    bed_result = calculate_bed(n_fx, dose_fx, alpha_beta)
    eqd2_result = calculate_eqd2(n_fx, dose_fx, alpha_beta)
except InvalidRadiobiologyInput as exc:
    st.error(str(exc))
    st.stop()

m1, m2, m3, m4 = st.columns(4)
with m1:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Total Dose</div>'
                f'<div class="rt-metric-value">{bed_result.total_dose_gy:.{settings["decimal_precision"]}f} Gy</div></div>', unsafe_allow_html=True)
with m2:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">BED</div>'
                f'<div class="rt-metric-value">{bed_result.bed_gy:.{settings["decimal_precision"]}f} Gy</div></div>', unsafe_allow_html=True)
with m3:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">EQD2</div>'
                f'<div class="rt-metric-value">{eqd2_result.eqd2_gy:.{settings["decimal_precision"]}f} Gy</div></div>', unsafe_allow_html=True)
with m4:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">d / (α/β)</div>'
                f'<div class="rt-metric-value">{dose_fx/alpha_beta:.2f}</div></div>', unsafe_allow_html=True)

classification = classify_bed_regimen(dose_fx, alpha_beta)

if visible_in_mode(settings):
    with section("Step-by-Step Calculation", settings, expanded_on_desktop=True):
        render_steps(bed_result.steps[:4], caption="BED derivation")
        render_steps(eqd2_result.steps[4:], caption="EQD2 derivation")

    with card("Clinical Interpretation"):
        clinical_alert(classification, level="yellow" if "Highly" in classification or "Hypofractionated" in classification else "green")
        st.write(
            f"For a tissue with α/β = {alpha_beta:g} Gy, this schedule delivers a BED of "
            f"{bed_result.bed_gy:.2f} Gy and an EQD2 of {eqd2_result.eqd2_gy:.2f} Gy. "
            "Compare against reference schedules below to judge whether this is more or less "
            "biologically aggressive than a conventional regimen for the same tissue."
        )
else:
    with card("Regimen Classification"):
        clinical_alert(classification, level="yellow" if "Highly" in classification or "Hypofractionated" in classification else "green")

if visible_in_mode(settings):
    with section("Interactive Graphs", settings, expanded_on_desktop=True):
        g1, g2 = st.columns(2)
        with g1:
            d_max = st.slider("Graph range: max dose/fraction (Gy)", 1.0, 30.0, 10.0, key="d_max_bed")
            d_arr, bed_arr = bed_vs_dose_per_fraction(n_fx, alpha_beta, d_max_gy=d_max)
            _, eqd2_arr = eqd2_vs_dose_per_fraction(n_fx, alpha_beta, d_max_gy=d_max)
            dual_axis_chart(
                d_arr, bed_arr, eqd2_arr, "Dose per Fraction (Gy)", "BED (Gy)", "EQD2 (Gy)",
                "BED & EQD2 vs Dose per Fraction", dark_mode=settings["dark_mode"], marker_x=dose_fx, key="chart_dual_dose",
            )
        with g2:
            n_max = st.slider("Graph range: max fractions", 2, 80, 40, key="n_max_bed")
            n_arr, bed_n_arr = bed_vs_fractions(dose_fx, alpha_beta, n_max=n_max)
            line_chart(n_arr, bed_n_arr, "Number of Fractions", "BED (Gy)", "BED vs Number of Fractions",
                       dark_mode=settings["dark_mode"], marker_x=n_fx, marker_label="Current", key="chart_bed_n")

    with section("3D BED Surface — Dose per Fraction × Alpha/Beta", settings, expanded_on_desktop=True):
        st.caption(
            "Rotate/zoom to explore how BED responds jointly to dose-per-fraction and tissue "
            "radiosensitivity (α/β) at the current number of fractions — replaces the flat "
            "'BED Sensitivity to Alpha/Beta' line chart with the full 2-parameter surface."
        )
        d_surf_max = st.slider("Surface range: max dose/fraction (Gy)", 2.0, 30.0, 12.0, key="surf_d_max")
        ab_surf_range = st.slider("Surface range: α/β (Gy)", 1.0, 20.0, (1.0, 15.0), key="surf_ab_range")
        d_axis = np.linspace(0.1, d_surf_max, 40)
        ab_axis = np.linspace(ab_surf_range[0], ab_surf_range[1], 40)
        D, AB = np.meshgrid(d_axis, ab_axis)
        Z = n_fx * D * (1 + D / AB)
        marker_z = bed_result.bed_gy if (0.1 <= dose_fx <= d_surf_max and ab_surf_range[0] <= alpha_beta <= ab_surf_range[1]) else None
        surface_3d_chart(
            d_axis, ab_axis, Z, "Dose/Fraction (Gy)", "Alpha/Beta (Gy)", "BED (Gy)",
            f"BED Surface at n = {n_fx:g} fractions", dark_mode=settings["dark_mode"],
            marker=(dose_fx, alpha_beta, marker_z) if marker_z is not None else None,
            marker_label="Current schedule", key="chart_bed_surface",
        )

if visible_in_mode(settings):
    st.subheader("Fractionation Comparison — Unlimited Schedules")
    with card("Schedules"):
        edited = st.data_editor(
            pd.DataFrame(st.session_state["schedules"]),
            num_rows="dynamic",
            column_config={
                "name": st.column_config.TextColumn("Schedule Name"),
                "n_fractions": st.column_config.NumberColumn("Fractions (n)", min_value=1, step=1),
                "dose_per_fraction_gy": st.column_config.NumberColumn("Dose/Fx (Gy)", min_value=0.01, step=0.05, format="%.2f"),
                "alpha_beta_gy": st.column_config.NumberColumn("α/β (Gy)", min_value=0.1, step=0.1, format="%.1f"),
            },
            use_container_width=True,
            key="schedule_editor",
        )
        st.session_state["schedules"] = edited.to_dict("records")

        comparison_rows = []
        for sch in st.session_state["schedules"]:
            try:
                r = calculate_bed(sch["n_fractions"], sch["dose_per_fraction_gy"], sch["alpha_beta_gy"])
                eqd2_r = calculate_eqd2(sch["n_fractions"], sch["dose_per_fraction_gy"], sch["alpha_beta_gy"])
                comparison_rows.append({
                    "Schedule": sch["name"],
                    "Total Dose (Gy)": round(r.total_dose_gy, 2),
                    "n": sch["n_fractions"],
                    "d (Gy)": sch["dose_per_fraction_gy"],
                    "α/β (Gy)": sch["alpha_beta_gy"],
                    "BED (Gy)": round(r.bed_gy, 2),
                    "EQD2 (Gy)": round(eqd2_r.eqd2_gy, 2),
                })
            except (InvalidRadiobiologyInput, TypeError, ValueError):
                continue

        if comparison_rows:
            comp_df = pd.DataFrame(comparison_rows)
            st.dataframe(comp_df, use_container_width=True, hide_index=True)
            grouped_bar_chart(
                comp_df["Schedule"], {"BED (Gy)": comp_df["BED (Gy)"], "EQD2 (Gy)": comp_df["EQD2 (Gy)"]},
                "Gy", "BED & EQD2 by Schedule", dark_mode=settings["dark_mode"], key="chart_schedule_grouped",
            )

            import plotly.graph_objects as go
            bubble = go.Figure(go.Scatter(
                x=comp_df["Total Dose (Gy)"], y=comp_df["EQD2 (Gy)"],
                mode="markers+text", text=comp_df["Schedule"], textposition="top center",
                marker=dict(size=(comp_df["BED (Gy)"] / comp_df["BED (Gy)"].max() * 40 + 12),
                            color=comp_df["α/β (Gy)"], colorscale="Viridis",
                            colorbar=dict(title="α/β (Gy)"), showscale=True, line=dict(width=1, color="white")),
                hovertemplate="<b>%{text}</b><br>Total Dose: %{x:.1f} Gy<br>EQD2: %{y:.1f} Gy<extra></extra>",
            ))
            bubble.update_layout(
                title="Schedule Efficiency — Total Dose vs EQD2 (bubble size = BED, color = α/β)",
                xaxis_title="Total Physical Dose (Gy)", yaxis_title="EQD2 (Gy)",
                template="plotly_dark" if settings["dark_mode"] else "plotly_white",
                height=420, margin=dict(l=40, r=20, t=60, b=40),
            )
            st.plotly_chart(bubble, use_container_width=True, key="chart_schedule_bubble")
else:
    # Clinical Mode: skip the comparison UI entirely, but still compute rows
    # for the schedules already saved in session state so PDF/Excel export
    # (unaffected by display mode) keeps working exactly as before.
    comparison_rows = []
    for sch in st.session_state["schedules"]:
        try:
            r = calculate_bed(sch["n_fractions"], sch["dose_per_fraction_gy"], sch["alpha_beta_gy"])
            eqd2_r = calculate_eqd2(sch["n_fractions"], sch["dose_per_fraction_gy"], sch["alpha_beta_gy"])
            comparison_rows.append({
                "Schedule": sch["name"], "Total Dose (Gy)": round(r.total_dose_gy, 2),
                "n": sch["n_fractions"], "d (Gy)": sch["dose_per_fraction_gy"],
                "α/β (Gy)": sch["alpha_beta_gy"], "BED (Gy)": round(r.bed_gy, 2), "EQD2 (Gy)": round(eqd2_r.eqd2_gy, 2),
            })
        except (InvalidRadiobiologyInput, TypeError, ValueError):
            continue

if visible_in_mode(settings):
    with section("References", settings, expanded_on_desktop=True):
        st.markdown(
            """
            - Fowler JF. *The linear-quadratic formula and progress in fractionated radiotherapy.* Br J Radiol. 1989.
            - ICRU Report 83. *Prescribing, Recording, and Reporting Photon-Beam IMRT.*
            - Joiner MC, van der Kogel A. *Basic Clinical Radiobiology*, 5th Ed.
            - Bentzen SM et al. *Bioeffect modeling and equieffective dose concepts in radiation oncology.* Radiother Oncol. 2012.
            """
        )

clinical_summary_card(
    settings,
    key_results=[
        ("BED", f"{bed_result.bed_gy:.2f} Gy"),
        ("EQD2", f"{eqd2_result.eqd2_gy:.2f} Gy"),
        ("Total Dose", f"{bed_result.total_dose_gy:.2f} Gy"),
    ],
    recommendation=classification,
)

calc_rows = [
    ("Number of fractions", f"{n_fx:g}"),
    ("Dose per fraction (Gy)", f"{dose_fx:g}"),
    ("Alpha/Beta (Gy)", f"{alpha_beta:g}"),
    ("Total dose (Gy)", f"{bed_result.total_dose_gy:.2f}"),
    ("BED (Gy)", f"{bed_result.bed_gy:.2f}"),
    ("EQD2 (Gy)", f"{eqd2_result.eqd2_gy:.2f}"),
]
export_and_reset_toolbar(
    module_name="fractionation",
    module_title="Fractionation Tools — BED / EQD2 Report",
    patient=patient_info_dict(),
    calculation_rows=calc_rows,
    equations=[
        r"BED = n \times d \times (1 + d / (\alpha/\beta))",
        r"EQD2 = BED / (1 + 2/(\alpha/\beta))",
    ],
    interpretation=classification,
    recommendations="Compare against institutional reference schedules before clinical application.",
    references=[
        "Fowler JF. Br J Radiol. 1989.",
        "ICRU Report 83.",
        "Joiner & van der Kogel, Basic Clinical Radiobiology, 5th Ed.",
    ],
    extra_sheets={"Schedule Comparison": pd.DataFrame(comparison_rows)} if comparison_rows else None,
    reset_keys=["schedules"],
)
