"""Central CSS injected once per page to give the app a consistent,
commercial-TPS-like appearance (rounded cards, status badges, typography)."""

from __future__ import annotations

import streamlit as st

DARK_VARS = """
    --bg: #0f1620;
    --bg-secondary: #16202c;
    --card-bg: #1a2532;
    --card-border: #27364a;
    --text-primary: #e8edf3;
    --text-secondary: #9aacc0;
    --accent: #2e7cf6;
    --accent-soft: rgba(46,124,246,0.12);
    --green: #2ecc71;
    --yellow: #f1c40f;
    --orange: #e67e22;
    --red: #e74c3c;
"""

LIGHT_VARS = """
    --bg: #f4f6f9;
    --bg-secondary: #ffffff;
    --card-bg: #ffffff;
    --card-border: #dde3ea;
    --text-primary: #16202c;
    --text-secondary: #55647a;
    --accent: #1a5fd6;
    --accent-soft: rgba(26,95,214,0.08);
    --green: #1c9c56;
    --yellow: #b8860b;
    --orange: #c8620a;
    --red: #c0392b;
"""


_MOBILE_RULES = """
    /* Force multi-column input rows to stack vertically */
    [data-testid="stHorizontalBlock"] {
        flex-direction: column !important;
    }
    [data-testid="stHorizontalBlock"] > div {
        width: 100% !important;
        min-width: 100% !important;
    }

    .rt-card {
        padding: 0.85rem 1rem;
        border-radius: 10px;
        margin-bottom: 0.6rem;
    }
    .rt-card h4 {
        font-size: 0.95rem;
        padding-bottom: 0.35rem;
        margin-bottom: 0.5rem;
    }

    .rt-header {
        padding: 0.5rem 0 0.75rem 0;
        margin-bottom: 0.75rem;
    }
    .rt-header h1 { font-size: 1.15rem; }
    .rt-header p { font-size: 0.78rem; }

    .rt-metric-value { font-size: 1.35rem; }
    .rt-metric-label { font-size: 0.68rem; }

    /* Full-width, larger-tap-target buttons */
    .stButton > button, .stDownloadButton > button {
        width: 100%;
        min-height: 2.6rem;
        font-size: 0.9rem;
    }

    /* Tighter default block spacing so scrolling covers more content per swipe */
    div[data-testid="stVerticalBlock"] > div {
        gap: 0.4rem;
    }

    /* Collapse Plotly toolbar clutter on small screens */
    .modebar { transform: scale(0.8); transform-origin: top right; }
"""


def inject_theme(dark_mode: bool = True, force_mobile_layout: bool = False) -> None:
    """Inject the app's CSS theme.

    Args:
        dark_mode: dark vs light color palette.
        force_mobile_layout: when True (user explicitly selected "Mobile
            Layout"), applies the mobile rule-set unconditionally,
            regardless of actual viewport width. The rule-set is ALSO
            always applied automatically under the `max-width: 700px`
            media query, so a narrow browser window gets the compact
            layout even with force_mobile_layout=False (Desktop Layout
            selected). This is purely responsive/spacing CSS — it never
            hides or removes content; that's governed independently by
            info mode (Research/Clinical), not by layout.
    """
    variables = DARK_VARS if dark_mode else LIGHT_VARS
    st.markdown(
        f"""
        <style>
        :root {{
            {variables}
        }}

        html, body, [class*="css"] {{
            font-family: "Segoe UI", "Inter", -apple-system, sans-serif;
        }}

        .stApp {{
            background: var(--bg);
            color: var(--text-primary);
        }}

        section[data-testid="stSidebar"] {{
            background: var(--bg-secondary);
            border-right: 1px solid var(--card-border);
        }}

        .rt-card {{
            background: var(--card-bg);
            border: 1px solid var(--card-border);
            border-radius: 14px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }}

        .rt-card h4 {{
            margin-top: 0;
            margin-bottom: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            color: var(--text-primary);
            border-bottom: 1px solid var(--card-border);
            padding-bottom: 0.5rem;
        }}

        .rt-badge {{
            display: inline-block;
            padding: 0.2rem 0.7rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.03em;
        }}
        .rt-badge-green {{ background: rgba(46,204,113,0.15); color: var(--green); }}
        .rt-badge-yellow {{ background: rgba(241,196,15,0.15); color: var(--yellow); }}
        .rt-badge-orange {{ background: rgba(230,126,34,0.15); color: var(--orange); }}
        .rt-badge-red {{ background: rgba(231,76,60,0.15); color: var(--red); }}

        .rt-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.75rem 0 1.25rem 0;
            border-bottom: 1px solid var(--card-border);
            margin-bottom: 1.25rem;
        }}
        .rt-header h1 {{
            font-size: 1.5rem;
            font-weight: 700;
            margin: 0;
        }}
        .rt-header p {{
            color: var(--text-secondary);
            margin: 0;
            font-size: 0.9rem;
        }}

        .rt-metric-value {{
            font-size: 1.8rem;
            font-weight: 700;
            color: var(--accent);
        }}
        .rt-metric-label {{
            color: var(--text-secondary);
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}

        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid var(--card-border);
        }}
        .stButton > button[kind="primary"] {{
            background: var(--accent);
            border: none;
        }}

        @media print {{
            section[data-testid="stSidebar"], header, .no-print {{ display: none !important; }}
        }}

        /* Automatic: any narrow viewport gets the mobile rule-set regardless of the Layout setting */
        @media (max-width: 700px) {{
            {_MOBILE_RULES}
        }}

        {"/* Forced: user explicitly selected Mobile Layout */" if force_mobile_layout else ""}
        {_MOBILE_RULES if force_mobile_layout else ""}
        </style>
        """,
        unsafe_allow_html=True,
    )
