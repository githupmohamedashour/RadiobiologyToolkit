"""Print buttons. Streamlit cannot trigger native OS print dialogs directly,
so these use a small JS bridge (window.print()) injected via components.html,
combined with print-specific CSS in assets/css/theme.py that hides the
sidebar/header when printing."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components


def _print_button(label: str, key: str) -> None:
    if st.button(label, key=key, use_container_width=True):
        components.html(
            "<script>window.parent.print();</script>", height=0, width=0
        )


def print_toolbar(module_name: str) -> None:
    st.markdown('<div class="no-print">', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        _print_button(f"🖨 Print {module_name}", key=f"print_module_{module_name}")
    with c2:
        _print_button("🖨 Print Entire Report", key=f"print_report_{module_name}")
    with c3:
        _print_button("🖨 Print Graph", key=f"print_graph_{module_name}")
    st.markdown("</div>", unsafe_allow_html=True)
