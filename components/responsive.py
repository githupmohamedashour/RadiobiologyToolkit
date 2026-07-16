"""Display-mode helpers for two INDEPENDENT presentation axes. This module
is presentation-layer only — nothing here computes, transforms, or
otherwise touches a radiobiological result. Every combination of the two
axes calls the exact same `calculations/*` functions with the exact same
arguments; only what gets *rendered* differs.

Axis 1 — Layout: "desktop" | "mobile"
    Responsive concerns ONLY: column stacking, spacing, button width,
    whether secondary content is collapsed into tap-to-open expanders vs.
    always-open cards, responsive sizing. Never changes how much
    information is shown — only how it's arranged.

Axis 2 — Info Mode: "research" | "clinical"
    Information-density concerns ONLY: Research shows everything
    (equations, derivations, references, clinical notes, research-oriented
    graphs). Clinical hides all of that entirely — not collapsed, not
    rendered at all — and adds a single "Clinical Summary" card per module.
    Never changes layout/responsiveness.

These two axes are independent: Desktop+Research, Desktop+Clinical,
Mobile+Research, and Mobile+Clinical are all fully supported, simultaneous
combinations.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional, Sequence

import streamlit as st

from components.cards import card
from components.alerts import traffic_light_badge

VALID_LAYOUTS = ("desktop", "mobile")
VALID_INFO_MODES = ("research", "clinical")


def get_layout(settings: dict) -> str:
    """Canonical layout, with backward-compatible migration from the older
    single-axis `display_mode` ("desktop"/"compact"/"clinical") and the
    even older boolean `compact_mode`."""
    layout = settings.get("layout")
    if layout in VALID_LAYOUTS:
        return layout
    legacy = settings.get("display_mode")
    if legacy == "compact":
        return "mobile"
    if settings.get("compact_mode"):
        return "mobile"
    return "desktop"


def get_info_mode(settings: dict) -> str:
    """Canonical info mode, with backward-compatible migration from the
    older single-axis `display_mode`."""
    mode = settings.get("info_mode")
    if mode in VALID_INFO_MODES:
        return mode
    legacy = settings.get("display_mode")
    if legacy == "clinical":
        return "clinical"
    return "research"


def is_mobile(settings: dict) -> bool:
    return get_layout(settings) == "mobile"


def is_clinical(settings: dict) -> bool:
    return get_info_mode(settings) == "clinical"


def visible_in_mode(settings: dict, hide_in_clinical: bool = True) -> bool:
    """Gate for entire sections that Clinical info mode hides completely
    (they remain fully visible — just collapsed into an expander if layout
    is Mobile — in Research info mode). Usage:

        if visible_in_mode(settings):
            with section("Step-by-Step Calculation", settings):
                render_steps(...)

    The code inside the `with` block simply never executes in Clinical
    mode — it still exists, unchanged, and runs again the instant the user
    switches to Research mode. This is governed purely by info mode and is
    completely independent of layout.
    """
    if hide_in_clinical and is_clinical(settings):
        return False
    return True


@contextmanager
def section(title: str, settings: dict, expanded_on_desktop: bool = True, expanded_on_mobile: bool = False) -> Iterator[None]:
    """Render a titled block of content. On Desktop layout this is the
    existing always-open `card()`. On Mobile layout it becomes a
    collapsed-by-default `st.expander`. This choice is governed purely by
    layout and is completely independent of info mode. Pair with
    `visible_in_mode()` at the call site to also hide the section entirely
    in Clinical info mode — this helper itself only chooses between
    card/expander and never hides content.
    """
    if is_mobile(settings):
        with st.expander(title, expanded=expanded_on_mobile):
            yield
    else:
        with card(title):
            yield


def clinical_summary_card(
    settings: dict,
    key_results: Sequence[tuple[str, str]],
    recommendation: str,
    risk_level: Optional[str] = None,
    warning: Optional[str] = None,
) -> None:
    """Render the single consolidated 'Clinical Summary' card that ends
    every module in Clinical info mode: key result(s), recommendation, risk
    level, and an important warning if applicable. No equations, no
    derivations, no educational text — just the numbers a clinician needs
    to act on. Only renders in Clinical info mode (independent of layout);
    Research mode already surfaces this information across its normal
    cards, so calling this there would just duplicate content.
    """
    if not is_clinical(settings):
        return

    with card("🩺 Clinical Summary"):
        if risk_level:
            traffic_light_badge(risk_level)
            st.write("")
        for label, value in key_results:
            st.markdown(f"**{label}:** {value}")
        st.divider()
        st.markdown(f"**Recommendation:** {recommendation}")
        if warning:
            st.warning(warning)
