"""Global sidebar: institution branding + quick settings + session save/load,
rendered once via app.py so it is consistent across all pages."""

from __future__ import annotations

import json

import streamlit as st

from components.patient_info import get_patient, PatientInfo
from components.responsive import get_layout, get_info_mode


def _default_settings() -> dict:
    return {
        "dark_mode": True,
        "language": "English",
        "units": "Gy",
        "decimal_precision": 2,
        "institution_name": "General Hospital - Radiotherapy Department",
        "layout": "desktop",      # "desktop" | "mobile"      — responsive/layout ONLY
        "info_mode": "research",  # "research" | "clinical"   — information density ONLY
    }


_LAYOUT_LABELS = {"desktop": "🖥️ Desktop Layout", "mobile": "📱 Mobile Layout"}
_LAYOUT_HELP = (
    "Layout ONLY — column stacking, spacing, button width, and whether secondary "
    "content collapses into tap-to-open sections. Never changes how much information "
    "is shown. Independent of Display Mode below."
)
_INFO_MODE_LABELS = {"research": "🔬 Research Mode", "clinical": "🩺 Clinical Mode"}
_INFO_MODE_HELP = (
    "Information density ONLY — Research shows equations, derivations, references, "
    "notes, and research-oriented graphs. Clinical hides all of that and adds one "
    "Clinical Summary card per module. Never changes layout. Independent of Display "
    "Layout above. All combinations compute identical results — only presentation differs."
)


def render_sidebar() -> dict:
    if "settings" not in st.session_state:
        st.session_state["settings"] = _default_settings()
    settings = st.session_state["settings"]
    # Backward-compat migration for sessions saved before the two axes were split.
    settings["layout"] = get_layout(settings)
    settings["info_mode"] = get_info_mode(settings)

    with st.sidebar:
        st.markdown("### ☢ Radiobiology Toolkit")
        st.caption(settings["institution_name"])
        st.divider()

        st.markdown("**Session**")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("💾 Save", use_container_width=True, help="Save session state to a JSON file"):
                _save_session()
        with col2:
            uploaded = st.file_uploader(
                "Load", type=["json"], label_visibility="collapsed", key="session_loader"
            )
            if uploaded is not None:
                _load_session(uploaded)

        st.divider()
        st.markdown("**Quick Settings**")

        layout_keys = list(_LAYOUT_LABELS.keys())
        settings["layout"] = st.radio(
            "Display Layout", layout_keys, format_func=lambda k: _LAYOUT_LABELS[k],
            index=layout_keys.index(settings["layout"]), key="sidebar_layout_radio",
            help=_LAYOUT_HELP,
        )
        info_mode_keys = list(_INFO_MODE_LABELS.keys())
        settings["info_mode"] = st.radio(
            "Display Mode", info_mode_keys, format_func=lambda k: _INFO_MODE_LABELS[k],
            index=info_mode_keys.index(settings["info_mode"]), key="sidebar_info_mode_radio",
            help=_INFO_MODE_HELP,
        )

        settings["dark_mode"] = st.toggle("Dark Mode", value=settings["dark_mode"], key="sidebar_dark_mode_toggle")
        settings["units"] = st.radio("Dose Units", ["Gy", "cGy"], horizontal=True,
                                      index=["Gy", "cGy"].index(settings["units"]), key="sidebar_units_radio")
        settings["decimal_precision"] = st.slider("Decimal Precision", 0, 4, settings["decimal_precision"], key="sidebar_precision_slider")

        st.divider()
        st.caption("Radiobiology Toolkit v1.0 — for research & education. Not a substitute for independent clinical verification.")

    st.session_state["settings"] = settings
    return settings


def _save_session() -> None:
    payload = {
        "patient": {
            k: (str(v) if v is not None else None) for k, v in vars(get_patient()).items()
        },
        "settings": st.session_state.get("settings", _default_settings()),
    }
    st.sidebar.download_button(
        "Download session.json",
        data=json.dumps(payload, indent=2),
        file_name="radiobiology_session.json",
        mime="application/json",
        use_container_width=True,
    )


def _load_session(uploaded_file) -> None:
    try:
        payload = json.load(uploaded_file)
        if "patient" in payload:
            st.session_state["patient"] = PatientInfo(**{
                k: v for k, v in payload["patient"].items()
                if k in PatientInfo.__dataclass_fields__
            })
        if "settings" in payload:
            st.session_state["settings"] = payload["settings"]
        st.sidebar.success("Session loaded.")
    except Exception as exc:  # noqa: BLE001
        st.sidebar.error(f"Could not load session: {exc}")
