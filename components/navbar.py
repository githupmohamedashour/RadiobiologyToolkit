"""Page header ('navbar') shown at the top of every module."""

from __future__ import annotations

import streamlit as st


def page_header(title: str, subtitle: str, badge: str | None = None) -> None:
    badge_html = f'<span class="rt-badge rt-badge-green">{badge}</span>' if badge else ""
    st.markdown(
        f"""
        <div class="rt-header">
            <div>
                <h1>{title}</h1>
                <p>{subtitle}</p>
            </div>
            <div>{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
