"""Module 4 — DVH Radiobiology Analysis: upload DVH exports, compute
dose-volume and radiobiological metrics, TCP/NTCP modeling."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card
from components.patient_info import patient_info_card, patient_info_dict
from components.charts import dvh_chart, differential_dvh_chart, line_chart, tcp_ntcp_overlay_chart, radar_chart, heatmap_chart
from components.export_toolbar import export_and_reset_toolbar
from components.responsive import section, visible_in_mode, is_clinical, clinical_summary_card
from calculations.dvh import parse_dvh_file, compute_dvh_metrics, constraint_status
from calculations.dicom_io import compute_dvhs_from_dicom, load_rtplan, DicomParsingError
from calculations.tcp import tcp_curve, eud
from calculations.ntcp import ntcp_curve, ntcp_lkb, DEFAULT_LKB_PARAMS

st.set_page_config(page_title="DVH Radiobiology Analysis", page_icon="📊", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("DVH Radiobiology Analysis", "Upload a DVH export for dose-volume and radiobiological analysis", badge="MODULE 4")

patient = patient_info_card()
organ_constraints_df = pd.read_csv("data/organ_constraints.csv")

curves = None
n_fx_dvh = 25

with card("Import Data"):
    source_mode = st.radio("Source", ["Text/CSV DVH Export", "DICOM RTDOSE + RTSTRUCT"], horizontal=True)

    if source_mode == "Text/CSV DVH Export":
        uploaded = st.file_uploader("DVH export (.txt or .csv)", type=["txt", "csv"])
        st.caption(
            "Accepts wide format (Dose, Structure1, Structure2, ...) or long format "
            "(Structure, Dose, Volume) as exported by most treatment planning systems."
        )
        n_fx_dvh = st.number_input("Number of fractions delivered (for BED/EQD2 of mean dose)", min_value=1, value=25, step=1)
        if uploaded is not None:
            curves = parse_dvh_file(uploaded.getvalue(), uploaded.name)

    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            rtdose_file = st.file_uploader("RTDOSE (.dcm)", type=["dcm"], key="rtdose_up")
        with c2:
            rtstruct_file = st.file_uploader("RTSTRUCT (.dcm)", type=["dcm"], key="rtstruct_up")
        with c3:
            rtplan_file = st.file_uploader("RTPLAN (.dcm, optional)", type=["dcm"], key="rtplan_up")
        st.caption(
            "DVHs are voxel-computed from the dose grid and rasterized structure contours. "
            "See README for rasterization assumptions/limitations before clinical use. "
            "RTPLAN is optional and, if provided, auto-fills the fraction count."
        )

        if rtplan_file is not None:
            try:
                plan = load_rtplan(rtplan_file)
                if plan.n_fractions_planned:
                    n_fx_dvh = int(plan.n_fractions_planned)
                    st.success(f"RTPLAN parsed: {plan.n_fractions_planned:g} fractions, "
                               f"Rx dose {plan.prescription_dose_gy or '—'} Gy, {len(plan.beam_names)} beam(s).")
            except DicomParsingError as exc:
                st.error(str(exc))

        n_fx_dvh = st.number_input("Number of fractions delivered (for BED/EQD2 of mean dose)", min_value=1, value=n_fx_dvh, step=1)

        if rtdose_file is not None and rtstruct_file is not None:
            try:
                with st.spinner("Voxelizing structures and computing DVHs..."):
                    curves = compute_dvhs_from_dicom(rtdose_file, rtstruct_file)
                if not curves:
                    st.warning("No overlapping structures found on the dose grid.")
            except DicomParsingError as exc:
                st.error(str(exc))
            except Exception as exc:  # noqa: BLE001
                st.error(f"Could not process DICOM files: {exc}")

if curves:
    structures = list(curves.keys())

    with card("Detected Structures"):
        st.write(f"{len(structures)} structure(s) detected: " + ", ".join(structures))

    if visible_in_mode(settings):
        dvh_col1, dvh_col2 = st.columns(2)
        with dvh_col1:
            dvh_chart({s: (c.dose_gy, c.volume_pct) for s, c in curves.items()}, dark_mode=settings["dark_mode"], key="chart_dvh")
        with dvh_col2:
            differential_dvh_chart({s: (c.dose_gy, c.volume_pct) for s, c in curves.items()}, dark_mode=settings["dark_mode"], key="chart_diff_dvh")
    else:
        dvh_chart({s: (c.dose_gy, c.volume_pct) for s, c in curves.items()}, dark_mode=settings["dark_mode"], key="chart_dvh")

    with card("Structure Metrics"):
        struct_ab = {}
        metrics_rows = []
        for s in structures:
            ab = st.number_input(f"α/β for {s} (Gy)", min_value=0.1, value=3.0, step=0.1, key=f"ab_{s}")
            struct_ab[s] = ab
            m = compute_dvh_metrics(curves[s], ab, n_fx_dvh)
            metrics_rows.append({
                "Structure": s, "Mean (Gy)": round(m.mean_dose_gy, 2), "Max (Gy)": round(m.max_dose_gy, 2),
                "Min (Gy)": round(m.min_dose_gy, 2), "BED (Gy)": round(m.bed_gy, 2), "EQD2 (Gy)": round(m.eqd2_gy, 2),
                "V5 (%)": round(m.v5, 1), "V10 (%)": round(m.v10, 1), "V20 (%)": round(m.v20, 1),
                "V30 (%)": round(m.v30, 1), "V40 (%)": round(m.v40, 1), "V50 (%)": round(m.v50, 1),
                "D2 (Gy)": round(m.d2, 2), "D95 (Gy)": round(m.d95, 2), "D98 (Gy)": round(m.d98, 2),
            })
        metrics_df = pd.DataFrame(metrics_rows)
        st.dataframe(metrics_df, use_container_width=True, hide_index=True)

    if is_clinical(settings):
        with card("Constraint Pass/Fail"):
            st.caption("Best-effort match of each structure name against the organ tolerance database (EQD2-based).")
            organ_names_lower = {o.lower(): o for o in organ_constraints_df["organ"]}
            for r in metrics_rows:
                s_lower = r["Structure"].lower()
                matched_organ = organ_names_lower.get(s_lower)
                if matched_organ is None:
                    matched_organ = next((o for key, o in organ_names_lower.items() if key in s_lower or s_lower in key), None)
                if matched_organ is None:
                    st.markdown(f"**{r['Structure']}** — no matching organ constraint found")
                    continue
                orow = organ_constraints_df[organ_constraints_df["organ"] == matched_organ].iloc[0]
                status = constraint_status(r["EQD2 (Gy)"], float(orow["tolerance_eqd2_gy"]))
                icon = "✅" if status == "PASS" else "🛑"
                st.markdown(
                    f"{icon} **{r['Structure']}** → matched to *{matched_organ}*: "
                    f"EQD2 {r['EQD2 (Gy)']:.1f} Gy vs {orow['tolerance_eqd2_gy']:.0f} Gy tolerance "
                    f"— **{status}**"
                )

    st.subheader("Radiobiological Modeling")

    if is_clinical(settings):
        c1, c2 = st.columns(2)
        with c1:
            target_structure = st.selectbox("Target structure (tumor)", structures, key="tcp_struct")
            tcd50 = st.number_input("TCD50 (Gy)", min_value=1.0, value=65.0, step=1.0)
            gamma50 = st.number_input("Gamma50", min_value=0.1, value=1.8, step=0.1)
            m = next(m for m in metrics_rows if m["Structure"] == target_structure)
            d_arr, tcp_arr = tcp_curve(tcd50, gamma50, d_max_gy=max(100.0, m["EQD2 (Gy)"] * 1.5))
            current_tcp = float(np.interp(m["EQD2 (Gy)"], d_arr, tcp_arr))
            st.metric(f"TCP ({target_structure})", f"{current_tcp:.1%}")
        with c2:
            oar_structure = st.selectbox("OAR structure", structures, key="ntcp_struct")
            lkb_organ = st.selectbox("LKB parameter set", list(DEFAULT_LKB_PARAMS.keys()), key="lkb_organ")
            params = DEFAULT_LKB_PARAMS[lkb_organ]
            curve = curves[oar_structure]
            diff_volume = np.abs(np.gradient(curve.volume_pct)) + 1e-9
            eud_val = eud(curve.dose_gy, diff_volume, a=1.0 / params.n if params.n != 0 else 1.0)
            current_ntcp = ntcp_lkb(eud_val, params)
            st.metric(f"EUD ({oar_structure})", f"{eud_val:.2f} Gy")
            st.metric(f"NTCP ({oar_structure})", f"{current_ntcp:.1%}")
    else:
        tab1, tab2, tab3, tab4 = st.tabs(["TCP", "NTCP (LKB)", "Structure Comparison", "TCP/NTCP Overlay"])

        with tab1:
            c1, c2 = st.columns(2)
            with c1:
                target_structure = st.selectbox("Target structure (tumor)", structures, key="tcp_struct")
                tcd50 = st.number_input("TCD50 (Gy)", min_value=1.0, value=65.0, step=1.0)
                gamma50 = st.number_input("Gamma50", min_value=0.1, value=1.8, step=0.1)
            with c2:
                m = next(m for m in metrics_rows if m["Structure"] == target_structure)
                d_arr, tcp_arr = tcp_curve(tcd50, gamma50, d_max_gy=max(100.0, m["EQD2 (Gy)"] * 1.5))
                line_chart(d_arr, tcp_arr, "EQD2 (Gy)", "TCP", "Tumor Control Probability Curve",
                           dark_mode=settings["dark_mode"], marker_x=m["EQD2 (Gy)"], marker_label=target_structure, key="chart_tcp")
            st.caption("TCP model: Niemierko logistic form. Reference: Niemierko & Goitein, Radiother Oncol 1993.")

        with tab2:
            c1, c2 = st.columns(2)
            with c1:
                oar_structure = st.selectbox("OAR structure", structures, key="ntcp_struct")
                lkb_organ = st.selectbox("LKB parameter set", list(DEFAULT_LKB_PARAMS.keys()), key="lkb_organ")
                params = DEFAULT_LKB_PARAMS[lkb_organ]
                st.caption(f"TD50={params.td50_1_gy} Gy, m={params.m}, n={params.n} (Burman et al. 1991 compilation)")
            with c2:
                curve = curves[oar_structure]
                diff_volume = np.abs(np.gradient(curve.volume_pct)) + 1e-9  # differential DVH as weights
                eud_val = eud(curve.dose_gy, diff_volume, a=1.0 / params.n if params.n != 0 else 1.0)
                st.metric(f"EUD ({oar_structure})", f"{eud_val:.2f} Gy")
                d_arr2, ntcp_arr = ntcp_curve(params, d_max_gy=max(100.0, params.td50_1_gy * 2))
                line_chart(d_arr2, ntcp_arr, "EUD (Gy)", "NTCP", f"NTCP Curve — {lkb_organ}",
                           dark_mode=settings["dark_mode"], key="chart_ntcp")
            st.caption("NTCP model: Lyman-Kutcher-Burman. Reference: Lyman 1985; Kutcher & Burman 1989, IJROBP.")

        with tab3:
            if len(structures) >= 2:
                radar_categories = ["Mean (Gy)", "Max (Gy)", "V20 (%)", "V30 (%)", "D95 (Gy)"]
                radar_series = {r["Structure"]: [r[c] for c in radar_categories] for r in metrics_rows}
                radar_chart(radar_categories, radar_series, dark_mode=settings["dark_mode"], key="chart_radar")

                heatmap_categories = ["Mean (Gy)", "Max (Gy)", "V20 (%)", "V30 (%)", "V40 (%)", "D95 (Gy)", "BED (Gy)", "EQD2 (Gy)"]
                heatmap_z = np.array([[r[c] for c in heatmap_categories] for r in metrics_rows])
                heatmap_chart(
                    heatmap_categories, [r["Structure"] for r in metrics_rows], heatmap_z, "Value",
                    "Structure Metrics Heatmap", dark_mode=settings["dark_mode"], key="chart_metrics_heatmap",
                )
            else:
                st.info("Upload a DVH with 2 or more structures to enable comparison.")

        with tab4:
            st.caption(
                "Both curves are plotted on a common notional dose axis (Gy) for illustrative "
                "comparison of the trade-off between tumor control and normal-tissue complication "
                "as dose escalates — the TCP dose axis (EQD2 to the target) and the NTCP dose axis "
                "(EUD to the OAR) are not necessarily numerically equivalent for a given patient's "
                "actual plan; treat this as a conceptual therapeutic-window plot, not a per-patient "
                "dose correspondence."
            )
            overlay_max = max(100.0, tcd50 * 1.5, params.td50_1_gy * 1.5)
            d_overlay, tcp_overlay = tcp_curve(tcd50, gamma50, d_max_gy=overlay_max)
            _, ntcp_overlay = ntcp_curve(params, d_max_gy=overlay_max)
            tcp_ntcp_overlay_chart(
                d_overlay, tcp_overlay, ntcp_overlay, "Dose (Gy, notional)",
                f"TCP ({target_structure}) vs NTCP ({lkb_organ}) — Therapeutic Window",
                dark_mode=settings["dark_mode"], key="chart_tcp_ntcp_overlay",
            )

    if is_clinical(settings):
        clinical_key_results = [
            ("Structures Analyzed", f"{len(structures)}"),
            (f"TCP ({target_structure})", f"{current_tcp:.1%}"),
            (f"NTCP ({oar_structure})", f"{current_ntcp:.1%}"),
        ]
    else:
        clinical_key_results = [("Structures Analyzed", f"{len(structures)}")]

    clinical_summary_card(
        settings,
        key_results=clinical_key_results,
        recommendation="Correlate DVH-derived metrics with published QUANTEC constraints before clinical use.",
    )

    calc_rows = [(f"{r['Structure']} — Mean/Max/BED/EQD2", f"{r['Mean (Gy)']} / {r['Max (Gy)']} / {r['BED (Gy)']} / {r['EQD2 (Gy)']}") for r in metrics_rows]
    export_and_reset_toolbar(
        module_name="dvh_analysis",
        module_title="DVH Radiobiology Analysis Report",
        patient=patient_info_dict(),
        calculation_rows=calc_rows,
        equations=[r"TCP(D)=\dfrac{1}{1+(TCD_{50}/D)^{4\gamma_{50}}}", r"NTCP = \Phi\left(\dfrac{EUD-TD_{50}}{m \cdot TD_{50}}\right)"],
        interpretation="See per-structure metrics and TCP/NTCP curves above.",
        recommendations="Correlate DVH-derived metrics with published QUANTEC constraints before clinical use.",
        references=["Niemierko & Goitein, Radiother Oncol 1993.", "Lyman 1985; Kutcher & Burman 1989, IJROBP.", "QUANTEC, IJROBP 2010."],
        extra_sheets={"DVH Metrics": metrics_df},
    )
else:
    with card("Get Started"):
        st.info("Upload a DVH file, or a matching RTDOSE + RTSTRUCT pair, above to begin analysis.")
