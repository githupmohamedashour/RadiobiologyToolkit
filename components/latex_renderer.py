"""LaTeX rendering helpers for showing radiobiology equations and their
substituted, step-by-step numeric derivations."""

from __future__ import annotations

from typing import Sequence

import streamlit as st


def render_equation(latex: str) -> None:
    st.latex(latex)


def render_steps(steps: Sequence[str], caption: str = "Step-by-step calculation") -> None:
    st.markdown(f"**{caption}**")
    for step in steps:
        st.latex(step)
