"""Reusable rounded 'card' UI primitives shared by every module page."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import streamlit as st


@contextmanager
def card(title: str | None = None) -> Iterator[None]:
    """Context manager rendering a bordered, rounded card with an optional
    title header. Usage:

        with card("Calculation"):
            st.write(...)
    """
    st.markdown('<div class="rt-card">', unsafe_allow_html=True)
    if title:
        st.markdown(f"<h4>{title}</h4>", unsafe_allow_html=True)
    yield
    st.markdown("</div>", unsafe_allow_html=True)


def metric_card(label: str, value: str, help_text: str | None = None) -> None:
    st.markdown(
        f"""
        <div class="rt-card" style="text-align:center;">
            <div class="rt-metric-label">{label}</div>
            <div class="rt-metric-value">{value}</div>
            {f'<div style="color:var(--text-secondary);font-size:0.78rem;margin-top:0.25rem;">{help_text}</div>' if help_text else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )
