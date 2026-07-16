"""Unit tests for components.responsive — the two INDEPENDENT display axes
(Layout: desktop/mobile; Info Mode: research/clinical). Presentation-layer
only; none of these touch calculations/*."""

from __future__ import annotations

from components.responsive import (
    get_layout, get_info_mode, is_mobile, is_clinical, visible_in_mode,
)


# --- Layout axis -----------------------------------------------------------

def test_get_layout_defaults_to_desktop():
    assert get_layout({}) == "desktop"


def test_get_layout_reads_explicit_value():
    assert get_layout({"layout": "mobile"}) == "mobile"
    assert get_layout({"layout": "desktop"}) == "desktop"


def test_get_layout_ignores_invalid_value():
    assert get_layout({"layout": "not_a_real_layout"}) == "desktop"


def test_get_layout_migrates_legacy_single_axis_display_mode():
    assert get_layout({"display_mode": "compact"}) == "mobile"
    assert get_layout({"display_mode": "desktop"}) == "desktop"
    assert get_layout({"display_mode": "clinical"}) == "desktop"  # clinical alone implied desktop layout


def test_get_layout_migrates_even_older_compact_mode_bool():
    assert get_layout({"compact_mode": True}) == "mobile"
    assert get_layout({"compact_mode": False}) == "desktop"


def test_is_mobile_matches_get_layout():
    assert is_mobile({"layout": "mobile"}) is True
    assert is_mobile({"layout": "desktop"}) is False


# --- Info Mode axis ----------------------------------------------------------

def test_get_info_mode_defaults_to_research():
    assert get_info_mode({}) == "research"


def test_get_info_mode_reads_explicit_value():
    assert get_info_mode({"info_mode": "clinical"}) == "clinical"
    assert get_info_mode({"info_mode": "research"}) == "research"


def test_get_info_mode_ignores_invalid_value():
    assert get_info_mode({"info_mode": "not_a_real_mode"}) == "research"


def test_get_info_mode_migrates_legacy_single_axis_display_mode():
    assert get_info_mode({"display_mode": "clinical"}) == "clinical"
    assert get_info_mode({"display_mode": "compact"}) == "research"  # compact alone implied research info
    assert get_info_mode({"display_mode": "desktop"}) == "research"


def test_is_clinical_matches_get_info_mode():
    assert is_clinical({"info_mode": "clinical"}) is True
    assert is_clinical({"info_mode": "research"}) is False


# --- Independence between the two axes --------------------------------------

def test_all_four_combinations_are_distinguishable():
    combos = [
        {"layout": "desktop", "info_mode": "research"},
        {"layout": "desktop", "info_mode": "clinical"},
        {"layout": "mobile", "info_mode": "research"},
        {"layout": "mobile", "info_mode": "clinical"},
    ]
    seen = set()
    for settings in combos:
        key = (is_mobile(settings), is_clinical(settings))
        assert key not in seen, f"Duplicate resolved combination for {settings}"
        seen.add(key)
    assert len(seen) == 4


def test_changing_layout_does_not_affect_info_mode():
    base = {"info_mode": "clinical"}
    for layout in ("desktop", "mobile"):
        settings = {**base, "layout": layout}
        assert get_info_mode(settings) == "clinical"


def test_changing_info_mode_does_not_affect_layout():
    base = {"layout": "mobile"}
    for info_mode in ("research", "clinical"):
        settings = {**base, "info_mode": info_mode}
        assert get_layout(settings) == "mobile"


# --- visible_in_mode: governed by Info Mode only, independent of Layout ----

def test_visible_in_mode_false_only_when_clinical_regardless_of_layout():
    for layout in ("desktop", "mobile"):
        assert visible_in_mode({"layout": layout, "info_mode": "research"}) is True
        assert visible_in_mode({"layout": layout, "info_mode": "clinical"}) is False


def test_visible_in_mode_respects_hide_in_clinical_false():
    assert visible_in_mode({"layout": "desktop", "info_mode": "clinical"}, hide_in_clinical=False) is True
