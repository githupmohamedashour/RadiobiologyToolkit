"""Module 3 — Re-irradiation.

Workflow (redesigned): historical treatment and the planned re-irradiation
course are clinically distinct concepts and are now collected separately.

  Section 1 — Previous Treatment Courses: historical courses only. Each row
  asks for the organ's own delivered dose (Dmax/Dmean), never a target/PTV
  prescription, since that's the only thing radiobiologically relevant to
  the organ's accumulated BED.

  Section 2 — Planned Re-irradiation Course: the course currently being
  planned. Asks for fractions and target/PTV dose (informational only, for
  the report — not fed into the organ-dose calculation, since the organ
  dose is exactly what this module solves for). The organ dose is NEVER
  requested here; it's the output.

All underlying math is unchanged and reused as-is: calculations.reirradiation
.accumulate_courses() and .max_tolerable_current_course() already treat the
latest-dated course as "current" and solve for its maximum tolerable dose
while holding every other course's BED fixed. This redesign only changes how
inputs are collected and results are labeled at the UI layer.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card
from components.responsive import section, visible_in_mode, is_clinical, clinical_summary_card
from components.patient_info import patient_info_card, patient_info_dict
from components.alerts import traffic_light_badge, clinical_alert
from components.charts import gauge_chart, grouped_bar_chart, threshold_timeline_chart, heatmap_chart
from components.export_toolbar import export_and_reset_toolbar
from calculations.reirradiation import (
    CourseInput, accumulate_courses, RECOVERY_MODELS,
    max_tolerable_current_course, max_tolerable_constraint_status,
)
from calculations.eqd2 import eqd2_from_bed

st.set_page_config(page_title="Re-irradiation", page_icon="♻️", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("Re-irradiation", "Previous-course BED/EQD2 accumulation vs. a solved maximum dose for the planned course", badge="MODULE 3")

patient = patient_info_card()

organ_df = pd.read_csv("data/organ_constraints.csv")

with card("Organ at Risk"):
    organ = st.selectbox("Organ", organ_df["organ"].tolist())
    orow = organ_df[organ_df["organ"] == organ].iloc[0]
    c1, c2, c3 = st.columns(3)
    with c1:
        alpha_beta = st.number_input("Alpha/Beta (Gy)", min_value=0.1, value=float(orow["alpha_beta_gy"]), step=0.1, format="%.2f")
    with c2:
        tolerance = st.number_input("Tolerance EQD2 (Gy)", min_value=1.0, value=float(orow["tolerance_eqd2_gy"]), step=1.0)
    with c3:
        default_metric = str(orow["dose_metric"])
        dose_metric = st.selectbox(
            "Organ dose metric to enter for previous courses", ["Max", "Mean"],
            index=["Max", "Mean"].index(default_metric),
            help="Which DVH parameter to read off each PREVIOUS plan for this organ. "
                 "The planned course's organ dose is calculated, not entered.",
        )
    st.caption(f"Endpoint: {orow['endpoint']} — Reference: {orow['reference']}")

with card("Biological Recovery Model"):
    if visible_in_mode(settings):
        st.caption(
            "Recovery models discount earlier courses' BED based on elapsed time, reflecting "
            "partial repair of subclinical damage. This is a debated area of the literature — "
            "'None' is the fully conservative, recommended default for safety-critical decisions."
        )
    model_keys = list(RECOVERY_MODELS.keys())
    recovery_key = st.selectbox(
        "Recovery model", model_keys,
        format_func=lambda k: RECOVERY_MODELS[k].label,
        index=0,
    )
    model = RECOVERY_MODELS[recovery_key]
    if visible_in_mode(settings):
        st.info(f"{model.description}\n\n**Reference:** {model.reference}")
        if model.key != "none":
            st.warning(
                "⚠️ This is an illustrative parameterization, not a validated per-patient dose "
                "limit. Use only to inform discussion, not as a stand-alone clinical decision."
            )

# ---------------------------------------------------------------------------
# Section 1 — Previous Treatment Courses (historical only)
# ---------------------------------------------------------------------------
if "previous_courses" not in st.session_state:
    st.session_state["previous_courses"] = [
        {"name": "Course 1", "technique": "3D-CRT", "date": "2018-01-01", "n_fractions": 25.0, "organ_dose_gy": 45.0},
    ]

with card("Section 1 — Previous Treatment Courses"):
    if visible_in_mode(settings):
        st.caption(
            f"Historical courses only. 'Organ D{dose_metric.lower()} (Gy)' is the **total** "
            f"D{dose_metric.lower()} delivered to {organ} in that course — read directly from "
            "that plan's DVH — never the target/PTV prescription dose. No prescription dose is "
            "needed here; previous BED/EQD2 is calculated directly from organ dose, fractions, "
            "and organ α/β."
        )
    prev_editor_df = pd.DataFrame(st.session_state["previous_courses"])
    if "organ_dose_gy" not in prev_editor_df.columns and "dose_per_fraction_gy" in prev_editor_df.columns:
        # Backward-compatible migration from the older per-fraction-only schema.
        prev_editor_df["organ_dose_gy"] = prev_editor_df["n_fractions"] * prev_editor_df["dose_per_fraction_gy"]
        prev_editor_df = prev_editor_df.drop(columns=["dose_per_fraction_gy"])

    edited_prev = st.data_editor(
        prev_editor_df,
        num_rows="dynamic",
        column_config={
            "name": st.column_config.TextColumn("Course Name"),
            "date": st.column_config.TextColumn("Treatment Date"),
            "technique": st.column_config.TextColumn("Technique"),
            "n_fractions": st.column_config.NumberColumn("Number of Fractions", min_value=1, step=1),
            "organ_dose_gy": st.column_config.NumberColumn(
                f"Organ D{dose_metric.lower()} (Gy)", min_value=0.0, step=0.5, format="%.2f"
            ),
        },
        column_order=["name", "date", "technique", "n_fractions", "organ_dose_gy"],
        use_container_width=True,
        key="previous_course_editor",
    )
    st.session_state["previous_courses"] = edited_prev.to_dict("records")

previous_courses = [
    CourseInput(
        name=r["name"], technique=r["technique"], date=str(r["date"]),
        n_fractions=r["n_fractions"], dose_per_fraction_gy=r["organ_dose_gy"] / r["n_fractions"],
    )
    for r in st.session_state["previous_courses"]
    if pd.notna(r.get("n_fractions")) and pd.notna(r.get("organ_dose_gy")) and r.get("n_fractions", 0) > 0
]

# ---------------------------------------------------------------------------
# Section 2 — Planned Re-irradiation Course (organ dose is SOLVED, not entered)
# ---------------------------------------------------------------------------
with card("Section 2 — Planned Re-irradiation Course"):
    if visible_in_mode(settings):
        st.caption(
            "The course currently being planned. Enter fractions and the target/PTV dose for "
            "documentation — the organ's own dose is deliberately **not** requested here, because "
            "determining the maximum safe organ dose is this module's whole purpose."
        )
    pc1, pc2 = st.columns(2)
    with pc1:
        planned_name = st.text_input("Course Name", value="Planned Re-irradiation Course", key="planned_name")
        planned_technique = st.text_input("Technique (optional)", value="", key="planned_technique")
        planned_date = st.date_input("Planned Treatment Date", value=date.today(), key="planned_date")
    with pc2:
        planned_n_fractions = st.number_input("Number of Fractions", min_value=1, value=3, step=1, key="planned_n_fractions")
        dose_spec_mode = st.radio(
            "Specify target (PTV) dose by:", ["Dose per fraction", "Total prescribed dose"],
            horizontal=True, key="planned_dose_spec_mode",
        )
        if dose_spec_mode == "Dose per fraction":
            target_dose_per_fraction = st.number_input("Target (PTV) dose per fraction (Gy)", min_value=0.1, value=6.0, step=0.5, key="planned_dose_per_fx")
            target_total_dose = planned_n_fractions * target_dose_per_fraction
        else:
            target_total_dose = st.number_input("Total prescribed target (PTV) dose (Gy)", min_value=0.1, value=18.0, step=0.5, key="planned_total_dose")
            target_dose_per_fraction = target_total_dose / planned_n_fractions
    if visible_in_mode(settings):
        st.caption(
            f"Target (PTV) prescription: {target_total_dose:.1f} Gy in {planned_n_fractions:g} fractions "
            f"({target_dose_per_fraction:.2f} Gy/fraction) — shown in the report for context only; "
            "not used to compute the organ's maximum tolerable dose below."
        )

# The planned course's ORGAN dose is unknown by construction — that's what
# we're solving for — so it enters the solver with a placeholder of 0.0.
# max_tolerable_current_course() never calls calculate_bed() on the current/
# planned course (only on every OTHER course), so this placeholder is never
# used in any BED/EQD2 formula; it only participates in a display-only
# "planned vs max" comparison we deliberately don't show for this course
# (see Maximum Tolerable Dose card below), since there is no pre-chosen
# organ dose here to compare against.
planned_course = CourseInput(
    name=planned_name.strip() or "Planned Re-irradiation Course",
    technique=planned_technique.strip() or "—",
    date=str(planned_date),
    n_fractions=planned_n_fractions,
    dose_per_fraction_gy=0.0,
)

previous_summary = accumulate_courses(organ, alpha_beta, tolerance, previous_courses, recovery_model_key=recovery_key) if previous_courses else None
max_tol = max_tolerable_current_course(
    organ, alpha_beta, tolerance, previous_courses + [planned_course], recovery_model_key=recovery_key,
)

# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
m1, m2, m3, m4 = st.columns(4)
prev_accumulated_eqd2 = previous_summary.accumulated_eqd2_gy if previous_summary else 0.0
prev_effective_eqd2 = previous_summary.effective_accumulated_eqd2_gy if previous_summary else 0.0
prev_remaining_eqd2 = previous_summary.remaining_eqd2_gy if previous_summary else tolerance
with m1:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Previous Courses — Accumulated EQD2 (no recovery)</div>'
                 f'<div class="rt-metric-value">{prev_accumulated_eqd2:.1f} Gy</div></div>', unsafe_allow_html=True)
with m2:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Previous Courses — Effective EQD2</div>'
                 f'<div class="rt-metric-value">{prev_effective_eqd2:.1f} Gy</div></div>', unsafe_allow_html=True)
with m3:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Remaining Tolerance (before planned course)</div>'
                 f'<div class="rt-metric-value">{prev_remaining_eqd2:.1f} Gy</div></div>', unsafe_allow_html=True)
with m4:
    st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Recovery Model</div>'
                 f'<div class="rt-metric-value" style="font-size:1rem;">{model.label.split("(")[0].strip()}</div></div>', unsafe_allow_html=True)

if previous_summary:
    with card("Risk Status — Burden From Previous Courses"):
        traffic_light_badge(previous_summary.risk_level, f"{previous_summary.percent_of_tolerance_used:.0f}% of tolerance already used")
        if visible_in_mode(settings):
            clinical_alert(
                f"Effective cumulative EQD2 for {organ} from previous courses is "
                f"{previous_summary.effective_accumulated_eqd2_gy:.1f} Gy "
                f"({previous_summary.percent_of_tolerance_used:.0f}% of the {tolerance:.0f} Gy tolerance for "
                f"{orow['endpoint']}), using the '{model.label}' recovery model. The fully "
                f"conservative (no-recovery) EQD2 is {previous_summary.accumulated_eqd2_gy:.1f} Gy.",
                level=previous_summary.risk_level,
            )
            if model.key == "none":
                st.caption(
                    "No biological recovery is assumed between courses (fully conservative, "
                    "worst-case assumption)."
                )

# Read-only combined breakdown: previous courses (as entered) + the planned
# course AT ITS SOLVED MAXIMUM dose (i.e. "if you deliver exactly the
# calculated ceiling, here's the full picture"). The planned row is built
# directly from already-computed max_tol fields — no new calculate_bed call.
breakdown_rows = []
if previous_summary:
    breakdown_rows += [
        {"Course": c.name, "Role": "Previous", "Technique": c.technique, "Date": c.date,
         "Total Dose (Gy)": round(c.total_dose_gy, 2), "BED (Gy)": round(c.bed_gy, 2),
         "Years Elapsed": round(c.years_elapsed, 2), "Recovery Applied": f"{c.recovery_fraction*100:.0f}%",
         "Effective BED (Gy)": round(c.effective_bed_gy, 2), "EQD2 (Gy)": round(c.eqd2_gy, 2)}
        for c in previous_summary.courses
    ]
if max_tol:
    breakdown_rows.append({
        "Course": f"{max_tol.current_course_name} (at maximum allowable dose)", "Role": "Planned",
        "Technique": planned_course.technique, "Date": planned_course.date,
        "Total Dose (Gy)": round(max_tol.max_total_physical_dose_gy, 2), "BED (Gy)": round(max_tol.budget_bed_gy, 2),
        "Years Elapsed": 0.0, "Recovery Applied": "0%",
        "Effective BED (Gy)": round(max_tol.budget_bed_gy, 2),
        "EQD2 (Gy)": round(eqd2_from_bed(max_tol.budget_bed_gy, alpha_beta), 2) if max_tol.budget_bed_gy > 0 else 0.0,
    })
course_df = pd.DataFrame(breakdown_rows)

with card("Course Breakdown (read-only summary)"):
    if visible_in_mode(settings):
        st.caption(
            "Summary only — previous courses are edited in Section 1 above; the planned "
            "course's fractions/target dose are edited in Section 2 above."
        )
    if not course_df.empty:
        st.dataframe(course_df, use_container_width=True, hide_index=True)
    else:
        st.info("Add at least one previous course or a planned course above to see a breakdown.")

if max_tol:
    tolerance_bed = max_tol.tolerance_bed_gy
    remaining_eqd2_budget = eqd2_from_bed(max_tol.budget_bed_gy, alpha_beta)
    constraint_status_label = max_tolerable_constraint_status(max_tol.budget_bed_gy, tolerance_bed)
    status_level = {"PASS": "green", "WARNING": "yellow", "EXCEEDED": "red"}[constraint_status_label]

    with card("Maximum Tolerable Dose — Planned Re-irradiation Course"):
        if visible_in_mode(settings):
            st.caption(
                f"Holding every PREVIOUS course's ({model.label.split('(')[0].strip()}-adjusted) BED fixed, "
                f"this solves for the maximum physical dose the **planned re-irradiation course** "
                f"({max_tol.current_course_n_fractions:g} fractions) could deliver to {organ} before "
                f"cumulative EQD2 reaches exactly 100% of its {tolerance:.0f} Gy tolerance."
            )
        traffic_light_badge(status_level, f"Constraint status: {constraint_status_label}")
        st.markdown(
            f"#### ➤ Under the **{model.label.split('(')[0].strip()}** recovery model, **{organ}** should "
            f"receive no more than **{max_tol.max_total_physical_dose_gy:.1f} Gy** (D{dose_metric.lower()}) "
            f"during the **planned re-irradiation course**."
        )
        mc1, mc2, mc3, mc4 = st.columns(4)
        with mc1:
            st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Max Allowable Organ Dmax/Dmean</div>'
                         f'<div class="rt-metric-value">{max_tol.max_total_physical_dose_gy:.1f} Gy</div></div>', unsafe_allow_html=True)
        with mc2:
            st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Equivalent Dose/Fraction to Organ</div>'
                         f'<div class="rt-metric-value">{max_tol.max_dose_per_fraction_gy:.2f} Gy</div></div>', unsafe_allow_html=True)
        with mc3:
            st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Remaining BED Budget</div>'
                         f'<div class="rt-metric-value">{max_tol.budget_bed_gy:.1f} Gy</div></div>', unsafe_allow_html=True)
        with mc4:
            st.markdown('<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">Remaining EQD2 Budget</div>'
                         f'<div class="rt-metric-value">{remaining_eqd2_budget:.1f} Gy</div></div>', unsafe_allow_html=True)

        if constraint_status_label == "EXCEEDED":
            clinical_alert(
                f"Previous course(s) alone have already used the full {organ} tolerance under the "
                f"'{model.label}' recovery model — no BED/EQD2 budget remains for the planned "
                "re-irradiation course at any dose.",
                level="red",
            )
        elif constraint_status_label == "WARNING":
            clinical_alert(
                f"Only a small remaining budget ({max_tol.budget_bed_gy:.1f} Gy BED / "
                f"{remaining_eqd2_budget:.1f} Gy EQD2, under 15% of tolerance) is available for "
                "the planned course — proceed with caution and multidisciplinary review.",
                level="yellow",
            )
        else:
            clinical_alert(
                f"A workable BED/EQD2 budget remains for the planned re-irradiation course under "
                f"the '{model.label}' recovery model.",
                level="green",
            )
        if visible_in_mode(settings):
            st.caption(
                "This is a BED/EQD2-budget calculation, not a validated per-patient dose-limit "
                "recommendation — correlate with imaging, prior treatment volumes/overlap, and "
                "institutional protocol before clinical use."
            )

if visible_in_mode(settings) and not course_df.empty:
    with section("Graphs", settings, expanded_on_desktop=True):
        # Chronological running-total EQD2 vs tolerance, with risk-band shading
        # (previous courses in delivered order, then the planned course at its
        # solved maximum dose as the final point).
        order = sorted(range(len(course_df)), key=lambda i: pd.to_datetime(course_df["Date"].iloc[i], errors="coerce") or pd.Timestamp.min)
        ordered_names = [course_df["Course"].iloc[i] for i in order]
        ordered_effective_bed = [course_df["Effective BED (Gy)"].iloc[i] for i in order]
        running_eqd2 = []
        running_total_bed = 0.0
        for b in ordered_effective_bed:
            running_total_bed += b
            running_eqd2.append(eqd2_from_bed(running_total_bed, alpha_beta))

        g1, g2 = st.columns([2, 1])
        with g1:
            threshold_timeline_chart(
                ordered_names, running_eqd2, tolerance, "Course (chronological)", "Cumulative Effective EQD2 (Gy)",
                f"Cumulative EQD2 vs Tolerance — {organ}", dark_mode=settings["dark_mode"], key="chart_eqd2_timeline",
            )
        with g2:
            gauge_chart(previous_summary.percent_of_tolerance_used if previous_summary else 0.0, 150,
                        f"Tolerance Used (Previous) — {organ}", dark_mode=settings["dark_mode"], key="chart_gauge")

        g3, g4 = st.columns(2)
        with g3:
            grouped_bar_chart(
                course_df["Course"],
                {"Total Dose (Gy)": course_df["Total Dose (Gy)"], "Effective BED (Gy)": course_df["Effective BED (Gy)"]},
                "Gy", "Total Dose vs Effective BED by Course", dark_mode=settings["dark_mode"], key="chart_bed_grouped",
            )
        with g4:
            heatmap_z = np.array([
                [row["BED (Gy)"], row["Effective BED (Gy)"], row["EQD2 (Gy)"], row["Years Elapsed"]]
                for _, row in course_df.iterrows()
            ])
            heatmap_chart(
                ["BED (Gy)", "Effective BED (Gy)", "EQD2 (Gy)", "Years Elapsed"], course_df["Course"], heatmap_z,
                "Value", "Per-Course Metrics Heatmap", dark_mode=settings["dark_mode"], key="chart_heatmap",
            )

if visible_in_mode(settings):
    with section("Organ Constraint Database", settings, expanded_on_desktop=True):
        st.dataframe(organ_df, use_container_width=True, hide_index=True)

    with section("References", settings, expanded_on_desktop=True):
        st.markdown(
            """
            - Marks LB et al. *Use of Normal Tissue Complication Probability Models in the Clinic (QUANTEC).*
              IJROBP. 2010.
            - Nieder C et al. *Tissue tolerance to reirradiation.* Semin Radiat Oncol. 2000.
            - Emami B et al. *Tolerance of normal tissue to therapeutic irradiation.* IJROBP. 1991.
            """
        )

calc_rows = [
    ("Organ", organ), ("Alpha/Beta (Gy)", f"{alpha_beta:g}"), ("Tolerance EQD2 (Gy)", f"{tolerance:g}"),
    ("Organ dose metric (previous courses)", f"D{dose_metric.lower()}"),
    ("Recovery model", model.label),
    ("Previous courses — accumulated EQD2, no recovery (Gy)", f"{prev_accumulated_eqd2:.2f}"),
    ("Previous courses — effective EQD2 (Gy)", f"{prev_effective_eqd2:.2f}"),
    ("Remaining tolerance before planned course (Gy EQD2)", f"{prev_remaining_eqd2:.2f}"),
    ("Planned course — fractions", f"{planned_n_fractions:g}"),
    ("Planned course — target (PTV) prescription (Gy)", f"{target_total_dose:.2f} ({target_dose_per_fraction:.2f} Gy/fx)"),
]
if max_tol:
    calc_rows += [
        ("Planned course — max allowable organ dose (Gy)", f"{max_tol.max_total_physical_dose_gy:.2f}"),
        ("Planned course — equivalent dose/fraction to organ (Gy)", f"{max_tol.max_dose_per_fraction_gy:.2f}"),
        ("Remaining BED budget for planned course (Gy)", f"{max_tol.budget_bed_gy:.2f}"),
        ("Remaining EQD2 budget for planned course (Gy)", f"{remaining_eqd2_budget:.2f}"),
        ("Constraint status", constraint_status_label),
    ]

export_and_reset_toolbar(
    module_name="reirradiation",
    module_title="Re-irradiation Accumulation Report",
    patient=patient_info_dict(),
    calculation_rows=calc_rows,
    equations=[r"BED_{total} = \sum_i n_i d_i (1 + d_i/(\alpha/\beta))", r"EQD2_{total} = BED_{total}/(1+2/(\alpha/\beta))",
               r"BED_{effective,i} = BED_i \times (1 - \min(f_{max},\ r \times \Delta t_i))",
               r"BED_{budget} = BED_{tolerance} - \sum_{previous} BED_{effective,i}"],
    interpretation=(f"{previous_summary.percent_of_tolerance_used:.0f}% of organ tolerance already used by "
                     f"previous courses under the '{model.label}' recovery model." if previous_summary else "-"),
    recommendations=(
        f"Under the '{model.label}' recovery model, {organ} should receive no more than "
        f"{max_tol.max_total_physical_dose_gy:.1f} Gy (D{dose_metric.lower()}) during the planned "
        f"re-irradiation course. Constraint status: {constraint_status_label}. Correlate with imaging "
        "and clinical exam; do not use recovery-adjusted values or this figure as a stand-alone "
        "dose-limit decision." if max_tol else "-"
    ),
    references=["QUANTEC, IJROBP 2010.", "Nieder C et al., Semin Radiat Oncol 2000.", "Emami B et al., IJROBP 1991."],
    extra_sheets={"Course Breakdown": course_df} if not course_df.empty else None,
    reset_keys=["previous_courses"],
)

if max_tol:
    clinical_key_results = [
        ("Organ", organ),
        ("Effective EQD2 (previous courses)", f"{prev_effective_eqd2:.1f} Gy"),
        ("Remaining Tolerance (before planned course)", f"{prev_remaining_eqd2:.1f} Gy"),
        ("Maximum Allowable Organ Dose (Planned Course)",
         f"{max_tol.max_total_physical_dose_gy:.1f} Gy (D{dose_metric.lower()}, "
         f"{max_tol.max_dose_per_fraction_gy:.2f} Gy/fraction)"),
        ("Constraint Status", constraint_status_label),
    ]
    clinical_recommendation = (
        f"Under the '{model.label}' recovery model, **{organ}** should receive no more than "
        f"**{max_tol.max_total_physical_dose_gy:.1f} Gy** (D{dose_metric.lower()}) during the "
        "planned re-irradiation course."
    )
    clinical_warning = None
    if constraint_status_label == "EXCEEDED":
        clinical_warning = f"Previous courses alone have already used the full {organ} tolerance."
    elif constraint_status_label == "WARNING":
        clinical_warning = "Only a small remaining budget is available — proceed with caution."

    clinical_summary_card(
        settings,
        key_results=clinical_key_results,
        recommendation=clinical_recommendation,
        risk_level=status_level,
        warning=clinical_warning,
    )
