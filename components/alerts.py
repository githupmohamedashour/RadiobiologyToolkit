"""Traffic-light badges and alert boxes used across modules (gap compensation,
re-irradiation tolerance, DVH constraint checks)."""

from __future__ import annotations

import streamlit as st

_LABELS = {
    "green": "WITHIN GUIDELINE",
    "yellow": "CAUTION",
    "orange": "EXCEEDS GUIDELINE",
    "red": "CRITICAL",
}


def traffic_light_badge(level: str, custom_label: str | None = None) -> None:
    label = custom_label or _LABELS.get(level, level.upper())
    st.markdown(
        f'<span class="rt-badge rt-badge-{level}">&#9679; {label}</span>',
        unsafe_allow_html=True,
    )


def clinical_alert(message: str, level: str = "green") -> None:
    icon = {"green": "✅", "yellow": "⚠️", "orange": "⚠️", "red": "🛑"}.get(level, "ℹ️")
    fn = {"green": st.success, "yellow": st.warning, "orange": st.warning, "red": st.error}.get(
        level, st.info
    )
    fn(f"{icon} {message}")
