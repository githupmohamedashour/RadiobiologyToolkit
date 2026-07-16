"""Module 2 — Treatment Gap Compensation."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card
from components.responsive import section, visible_in_mode, is_clinical, clinical_summary_card
from components.patient_info import patient_info_card, patient_info_dict
from components.alerts import traffic_light_badge, clinical_alert
from components.charts import timeline_chart, strategy_comparison_chart, bar_chart
from components.export_toolbar import export_and_reset_toolbar
from calculations.interruption import analyze_gap
from calculations.compensation_strategies import (
    conventional_2gy_strategy, user_defined_strategy,
    hyperfractionation_bid_strategy, combined_strategy,
)

st.set_page_config(page_title="Treatment Gap Compensation", page_icon="📆", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("Treatment Gap Compensation", "LQ-model gap analysis and RCR-style compensation guidance", badge="MODULE 2")

patient = patient_info_card()

tumor_df = pd.read_csv("data/rcr_guidelines.csv")

with card("Treatment & Tumor Parameters"):
    c1, c2, c3 = st.columns(3)
    with c1:
        start_date = st.date_input("Treatment start date", value=date.today() - timedelta(days=14))
        n_fx_planned = st.number_input("Planned fractions", min_value=1, value=30, step=1)
        dose_fx = st.number_input("Dose per fraction (Gy)", min_value=0.01, value=2.0, step=0.1, format="%.2f")
    with c2:
        tumor_type = st.selectbox("Tumor Type", tumor_df["tumor_type"].tolist())
        row = tumor_df[tumor_df["tumor_type"] == tumor_type].iloc[0]
        alpha_beta = st.number_input("Alpha/Beta (Gy)", min_value=0.1, value=10.0, step=0.1, format="%.1f")
        tk = st.number_input("Onset of repopulation, Tk (days)", min_value=0.0, value=float(row["onset_repopulation_days"]), step=1.0)
    with c3:
        k = st.number_input("Repopulation rate, k (Gy/day)", min_value=0.0, value=float(row["k_gy_per_day"]), step=0.05, format="%.2f")
        max_gap = st.number_input("Max recommended gap (days, RCR-style)", min_value=1.0, value=float(row["max_recommended_gap_days"]), step=1.0)

with card("Gap Details"):
    c1, c2 = st.columns(2)
    with c1:
        has_gap = st.checkbox("Treatment gap occurred", value=True)
        gap_start = st.date_input("Gap start date", value=date.today() - timedelta(days=5), disabled=not has_gap)
    with c2:
        gap_end = st.date_input("Gap end date", value=date.today() - timedelta(days=1), disabled=not has_gap)

result = analyze_gap(
    start_date=start_date, n_fractions_planned=n_fx_planned, dose_per_fraction_gy=dose_fx,
    alpha_beta_gy=alpha_beta, gap_start=gap_start if has_gap else None, gap_end=gap_end if has_gap else None,
    tk_days=tk, k_gy_per_day=k, max_recommended_gap_days=max_gap,
)

# Planned (gap-free) OTT and the loss attributable specifically to the gap,
# both derived by re-calling the SAME analyze_gap() function with no gap —
# no new calculation logic, just composing the existing pure function twice.
planned_result = analyze_gap(
    start_date=start_date, n_fractions_planned=n_fx_planned, dose_per_fraction_gy=dose_fx,
    alpha_beta_gy=alpha_beta, gap_start=None, gap_end=None,
    tk_days=tk, k_gy_per_day=k, max_recommended_gap_days=max_gap,
)
gap_attributable_bed_loss = result.bed_loss_gy - planned_result.bed_loss_gy
gap_days_n = (gap_end - gap_start).days + 1 if has_gap and gap_end >= gap_start else 0

if is_clinical(settings):
    m1, m2, m3, m4, m5 = st.columns(5)
    for col, label, value in zip(
        (m1, m2, m3, m4, m5),
        ("Planned OTT", "Actual OTT", "Gap Duration", "BED Loss", "Gap-Attributable Loss"),
        (f"{planned_result.overall_treatment_time_days} days", f"{result.overall_treatment_time_days} days",
         f"{gap_days_n} days", f"{result.bed_loss_gy:.2f} Gy", f"{gap_attributable_bed_loss:.2f} Gy"),
    ):
        with col:
            st.markdown(f'<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">{label}</div>'
                         f'<div class="rt-metric-value" style="font-size:1.3rem;">{value}</div></div>', unsafe_allow_html=True)
else:
    m1, m2, m3, m4 = st.columns(4)
    for col, label, value in zip(
        (m1, m2, m3, m4),
        ("Original BED", "BED Loss", "Overall Treatment Time", "Status"),
        (f"{result.original_bed_gy:.2f} Gy", f"{result.bed_loss_gy:.2f} Gy",
         f"{result.overall_treatment_time_days} days", None),
    ):
        with col:
            if value:
                st.markdown(f'<div class="rt-card" style="text-align:center;"><div class="rt-metric-label">{label}</div>'
                             f'<div class="rt-metric-value">{value}</div></div>', unsafe_allow_html=True)
            else:
                with card():
                    st.markdown('<div class="rt-metric-label" style="text-align:center;">Status</div>', unsafe_allow_html=True)
                    st.markdown('<div style="text-align:center;padding-top:4px;">', unsafe_allow_html=True)
                    traffic_light_badge(result.traffic_light)
                    st.markdown("</div>", unsafe_allow_html=True)

if visible_in_mode(settings):
    with card("Clinical Recommendation"):
        clinical_alert(result.recommendation, level=result.traffic_light)
        if result.bed_loss_gy > 0:
            st.write(
                f"Total BED loss to recover: **{result.bed_loss_gy:.2f} Gy**. "
                "See **Compensation Strategy Comparison** below for clinically deliverable options — "
                "a single make-up fraction is not shown here, as it frequently requires a fraction "
                "size that isn't physically deliverable."
            )

    with section("Treatment Timeline", settings, expanded_on_desktop=True):
        pre_gap_days = max(0, (gap_start - start_date).days) if has_gap else result.overall_treatment_time_days
        events = [
            {"task": "Treatment (pre-gap)", "start": 0, "end": pre_gap_days, "color": "#2e7cf6"},
        ]
        if gap_days_n > 0:
            events.append({"task": "Gap", "start": pre_gap_days, "end": pre_gap_days + gap_days_n, "color": "#e74c3c"})
        timeline_chart(events, dark_mode=settings["dark_mode"], key="gap_timeline")

    with section("References", settings, expanded_on_desktop=True):
        st.markdown(
            """
            - Royal College of Radiologists. *The Timely Delivery of Radical Radiotherapy: Guidelines for the
              Management of Unscheduled Treatment Interruptions*, 4th Edition.
            - Withers HR et al. *The hazard of accelerated tumor clonogen repopulation during radiotherapy.*
              Acta Oncol. 1988.
            - Fowler JF. *Rapid repopulation in radiotherapy: a debate on mechanism.* IJROBP.
            """
        )

# ---------------------------------------------------------------------------
# ADDITIVE EXTENSION — Compensation Strategy Comparison
# This section is purely additive: it reuses result.bed_loss_gy and
# result.current_effective_bed_gy (both computed above, unchanged) as inputs,
# and does not alter any calculation, chart, or report above this point.
# ---------------------------------------------------------------------------
if visible_in_mode(settings):
    st.header("Compensation Strategy Comparison")
    st.caption(
        "Explore clinically deliverable ways to recover the BED loss calculated above. "
        "A single make-up fraction is not offered as an option — for most real gaps it would "
        "require a fraction size that isn't physically deliverable."
    )
else:
    st.header("Compensation")

with card("Compensation Options"):
    st.markdown("**1 — Conventional Compensation (2 Gy Fractions)**")
    st.caption("Computed automatically below using whole 2 Gy fractions — no additional input needed.")

    st.markdown("**2 — User-Defined Fraction Size**")
    user_dose_fx = st.select_slider(
        "Compensation fraction size (Gy)", options=[1.8, 2.0, 2.2, 2.5, 3.0], value=2.0, key="comp_user_dose"
    )

    st.markdown("**3 — Hyperfractionation (BID)**")
    c1, c2, c3 = st.columns(3)
    with c1:
        bid_dose_fx = st.number_input("BID fraction size (Gy)", min_value=0.1, value=1.2, step=0.1, key="comp_bid_dose")
    with c2:
        bid_fx_per_day = st.number_input("Fractions per day", min_value=1, max_value=3, value=2, step=1, key="comp_bid_fpd")
    with c3:
        bid_interval_h = st.number_input("Min interfraction interval (h)", min_value=1.0, value=6.0, step=0.5, key="comp_bid_interval")

    st.markdown("**4 — Combined Strategy**")
    c1, c2, c3 = st.columns(3)
    with c1:
        combo_treat_weekends = st.checkbox("Treat through weekends", value=True, key="comp_combo_weekends")
    with c2:
        combo_dose_fx = st.number_input("Combined fraction size (Gy)", min_value=0.1, value=bid_dose_fx, step=0.1, key="comp_combo_dose")
    with c3:
        combo_fx_per_day = st.number_input("Combined fractions/day", min_value=1, max_value=3, value=bid_fx_per_day, step=1, key="comp_combo_fpd")

strategies = [
    conventional_2gy_strategy(
        result.bed_loss_gy, alpha_beta, result.current_effective_bed_gy, result.overall_treatment_time_days,
    ),
    user_defined_strategy(
        result.bed_loss_gy, alpha_beta, result.current_effective_bed_gy, user_dose_fx, result.overall_treatment_time_days,
    ),
    hyperfractionation_bid_strategy(
        result.bed_loss_gy, alpha_beta, result.current_effective_bed_gy, bid_dose_fx, bid_fx_per_day,
        bid_interval_h, result.overall_treatment_time_days,
    ),
    combined_strategy(
        result.bed_loss_gy, alpha_beta, result.current_effective_bed_gy, combo_dose_fx, combo_fx_per_day,
        combo_treat_weekends, bid_interval_h, result.overall_treatment_time_days,
    ),
]

for s in strategies:
    if s.warning:
        st.warning(f"**{s.strategy}:** {s.warning}")

strategy_df = pd.DataFrame([
    {
        "Strategy": s.strategy, "Extra Fractions": round(s.extra_fractions, 1),
        "Fraction Size (Gy)": s.dose_per_fraction_gy, "Extra Days": s.extra_days,
        "Final BED (Gy)": round(s.final_bed_gy, 1), "Final EQD2 (Gy)": round(s.final_eqd2_gy, 1),
        "New OTT (days)": s.new_ott_days, "BED Recovery (%)": round(s.bed_recovery_pct, 0),
        "Notes": s.notes,
    }
    for s in strategies
])

best_idx = strategy_df[strategy_df["BED Recovery (%)"] >= 99.0]["New OTT (days)"].idxmin() \
    if (strategy_df["BED Recovery (%)"] >= 99.0).any() else strategy_df["New OTT (days)"].idxmin()
best_strategy_row = strategy_df.loc[best_idx]

if visible_in_mode(settings):
    with card("Strategy Comparison Table"):
        def _highlight_best(row):
            return ["background-color: rgba(46,204,113,0.18)" if row.name == best_idx else "" for _ in row]

        st.dataframe(
            strategy_df.drop(columns=["Notes"]).style.apply(_highlight_best, axis=1),
            use_container_width=True, hide_index=True,
        )
        st.success(
            f"**{best_strategy_row['Strategy']}** restores the planned BED with the shortest "
            f"overall treatment time ({best_strategy_row['New OTT (days)']:.0f} days) among the "
            "options that fully recover the calculated BED loss."
        )

    with section("Clinical Notes by Strategy", settings, expanded_on_desktop=True):
        for s in strategies:
            st.markdown(f"**{s.strategy}**")
            st.caption(s.notes)

    with section("Strategy Comparison Graphs", settings, expanded_on_desktop=True):
        g1, g2 = st.columns(2)
        with g1:
            strategy_comparison_chart(
                strategy_df["Strategy"], strategy_df["New OTT (days)"], strategy_df["Final BED (Gy)"],
                strategy_df["Extra Fractions"], strategy_df["Fraction Size (Gy)"], strategy_df["Final EQD2 (Gy)"],
                dark_mode=settings["dark_mode"], key="chart_strategy_comparison",
            )
        with g2:
            bar_chart(
                strategy_df["Strategy"], strategy_df["BED Recovery (%)"], "BED Recovery (%)",
                "BED Recovery by Strategy", dark_mode=settings["dark_mode"], key="chart_strategy_recovery",
            )
else:
    with card("Recommended Strategy"):
        st.markdown(
            f"#### ➤ Recommended strategy: **{best_strategy_row['Strategy']}**\n\n"
            f"**Estimated compensation:** {best_strategy_row['Extra Fractions']:.1f} extra fraction(s) "
            f"at {best_strategy_row['Fraction Size (Gy)']:.2f} Gy "
            f"({best_strategy_row['BED Recovery (%)']:.0f}% of lost BED restored)\n\n"
            f"**Final OTT:** {best_strategy_row['New OTT (days)']:.0f} days"
        )

calc_rows = [
    ("Tumor type", tumor_type),
    ("Planned fractions", f"{n_fx_planned}"),
    ("Dose per fraction (Gy)", f"{dose_fx:g}"),
    ("Alpha/Beta (Gy)", f"{alpha_beta:g}"),
    ("Original BED (Gy)", f"{result.original_bed_gy:.2f}"),
    ("Overall treatment time (days)", f"{result.overall_treatment_time_days}"),
    ("BED loss (Gy)", f"{result.bed_loss_gy:.2f}"),
    ("Current effective BED (Gy)", f"{result.current_effective_bed_gy:.2f}"),
    ("Status", result.traffic_light.upper()),
]
for s in strategies:
    calc_rows.append((
        f"{s.strategy} — extra fx / dose / OTT",
        f"{s.extra_fractions:.1f} fx / {s.dose_per_fraction_gy:.2f} Gy / {s.new_ott_days} days "
        f"(Final EQD2 {s.final_eqd2_gy:.1f} Gy, {s.bed_recovery_pct:.0f}% recovered)",
    ))

recommendations_text = (
    f"{result.recommendation} Recommended compensation strategy: "
    f"**{best_strategy_row['Strategy']}** — {best_strategy_row['Extra Fractions']:.1f} extra "
    f"fraction(s) at {best_strategy_row['Fraction Size (Gy)']:.2f} Gy, restoring "
    f"{best_strategy_row['BED Recovery (%)']:.0f}% of the lost BED within a new overall "
    f"treatment time of {best_strategy_row['New OTT (days)']:.0f} days. See the full "
    "Compensation Strategy Comparison table for all deliverable options."
)

clinical_summary_card(
    settings,
    key_results=[
        ("Planned OTT", f"{planned_result.overall_treatment_time_days} days"),
        ("Actual OTT", f"{result.overall_treatment_time_days} days"),
        ("Gap Duration", f"{gap_days_n} days"),
        ("BED Loss", f"{result.bed_loss_gy:.2f} Gy"),
        ("Gap-Attributable BED Loss", f"{gap_attributable_bed_loss:.2f} Gy"),
        ("Recommended Strategy", f"{best_strategy_row['Strategy']}"),
        ("Estimated Compensation",
         f"{best_strategy_row['Extra Fractions']:.1f} fx @ {best_strategy_row['Fraction Size (Gy)']:.2f} Gy"),
        ("Final OTT", f"{best_strategy_row['New OTT (days)']:.0f} days"),
    ],
    recommendation=recommendations_text,
    risk_level=result.traffic_light,
)

export_and_reset_toolbar(
    module_name="treatment_gap",
    module_title="Treatment Gap Compensation Report",
    patient=patient_info_dict(),
    calculation_rows=calc_rows,
    equations=[
        r"BED_{loss} = k \times \max(0,\ T - T_k)",
        r"BED_{extra} = n_{extra} \times d \times (1 + d/(\alpha/\beta))",
    ],
    interpretation=recommendations_text,
    recommendations=recommendations_text,
    references=["RCR Timely Delivery of Radical Radiotherapy, 4th Ed.", "Withers HR et al. Acta Oncol. 1988."],
    extra_sheets={"Compensation Strategies": strategy_df},
)
