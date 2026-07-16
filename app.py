"""
Radiobiology Toolkit — clinical-grade radiobiology calculation suite.

Entry point. Sets page config, injects the global theme, renders the shared
sidebar, and presents a dashboard landing page with module shortcuts.
Individual modules live in pages/ as standard Streamlit multipage files.
"""

from __future__ import annotations

import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card

st.set_page_config(
    page_title="Radiobiology Toolkit",
    page_icon="☢️",
    layout="wide",
    initial_sidebar_state="expanded",
)

settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))

page_header(
    "Radiobiology Toolkit",
    "Clinical-grade fractionation, gap-compensation, re-irradiation, and DVH radiobiology analysis suite",
    badge="RESEARCH & EDUCATION USE",
)

st.markdown(
    """
    Use the sidebar navigation to open a module. Patient information you enter
    in one module carries across the whole session, and every module supports
    print, PDF, Excel and CSV export.
    """
)

modules = [
    ("01_Fractionation.py", "🎯", "Fractionation Tools",
     "BED / EQD2 calculators, unlimited schedule comparison, interactive sensitivity graphs."),
    ("02_Treatment_Gap.py", "📆", "Treatment Gap Compensation",
     "LQ-model gap analysis, repopulation loss, compensation dose, traffic-light guidance."),
    ("03_Reirradiation.py", "♻️", "Re-irradiation",
     "Multi-course BED/EQD2 accumulation, organ tolerance database, risk gauges."),
    ("04_DVH_Analysis.py", "📊", "DVH Radiobiology Analysis",
     "Upload DVHs, compute dose metrics, TCP/NTCP, LKB model, structure comparison."),
    ("05_References.py", "📚", "References",
     "Scientific sources underlying every model in this toolkit."),
    ("06_Settings.py", "⚙️", "Settings",
     "Theme, language, units, precision, and institution branding."),
]

cols = st.columns(3)
for i, (target, icon, title, desc) in enumerate(modules):
    with cols[i % 3]:
        with card():
            st.markdown(f"### {icon} {title}")
            st.write(desc)
            st.page_link(f"pages/{target}", label=f"Open {title}", icon="➡️")

st.divider()
st.caption(
    "This software provides research and educational radiobiological estimates based on "
    "the linear-quadratic model and published literature. All outputs must be independently "
    "verified by a qualified medical physicist before any clinical use."
)
