"""Module 6 — Settings: theme, language, units, precision, institution branding."""

from __future__ import annotations

import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card
from components.responsive import get_layout, get_info_mode

st.set_page_config(page_title="Settings", page_icon="⚙️", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("Settings", "Application preferences and institution branding", badge="MODULE 6")

with card("Appearance"):
    settings["dark_mode"] = st.toggle("Dark Mode", value=settings["dark_mode"], key="settings_dark_mode_toggle")

    st.markdown("**Display Layout** — responsive/layout only, never hides information")
    layout_keys = ["desktop", "mobile"]
    layout_labels = {"desktop": "🖥️ Desktop Layout", "mobile": "📱 Mobile Layout"}
    settings["layout"] = st.radio(
        "Display Layout", layout_keys, format_func=lambda k: layout_labels[k],
        index=layout_keys.index(get_layout(settings)), key="settings_layout_radio",
        label_visibility="collapsed",
        help="Column stacking, spacing, button width, and collapsible sections. "
             "Never changes how much information is shown.",
    )

    st.markdown("**Display Mode** — information density only, never changes layout")
    info_mode_keys = ["research", "clinical"]
    info_mode_labels = {"research": "🔬 Research Mode", "clinical": "🩺 Clinical Mode"}
    settings["info_mode"] = st.radio(
        "Display Mode", info_mode_keys, format_func=lambda k: info_mode_labels[k],
        index=info_mode_keys.index(get_info_mode(settings)), key="settings_info_mode_radio",
        label_visibility="collapsed",
        help="Research shows equations, derivations, references, notes, and research-"
             "oriented graphs. Clinical hides all of that and adds one Clinical Summary "
             "card per module. All combinations compute identical results — only "
             "presentation differs.",
    )
    if settings["info_mode"] == "clinical":
        st.info(
            "🩺 Clinical Mode hides step-by-step math, references, clinical notes, and "
            "research-oriented graphs across every module, and adds a single Clinical "
            "Summary card at the end of each page. Nothing is deleted — switch back to "
            "Research Mode any time to see it again. Independent of Display Layout above."
        )

    settings["language"] = st.selectbox("Language", ["English", "Arabic"], index=["English", "Arabic"].index(settings["language"]), key="settings_language_select")
    if settings["language"] == "Arabic":
        st.info("Arabic UI translation is planned; calculation engines are language-independent.")

with card("Units & Precision"):
    settings["units"] = st.radio("Dose Units", ["Gy", "cGy"], horizontal=True, index=["Gy", "cGy"].index(settings["units"]), key="settings_units_radio")
    settings["decimal_precision"] = st.slider("Decimal Precision (display)", 0, 4, settings["decimal_precision"], key="settings_precision_slider")

with card("Institution Branding"):
    settings["institution_name"] = st.text_input("Institution Name", value=settings["institution_name"], key="settings_institution_name")
    logo = st.file_uploader("Hospital Logo (PNG/JPG)", type=["png", "jpg", "jpeg"], key="settings_logo_uploader")
    if logo is not None:
        st.session_state["institution_logo"] = logo.getvalue()
        st.image(logo, width=200, caption="Logo preview — used on generated PDF reports")
    elif st.session_state.get("institution_logo"):
        st.image(st.session_state["institution_logo"], width=200, caption="Current logo")

st.session_state["settings"] = settings
st.success("Settings are saved automatically for this session. Use 'Save Session' in the sidebar to persist them to a file.")
