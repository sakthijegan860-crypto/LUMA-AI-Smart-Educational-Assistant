"""Midnight navy & warm gold UI theme, responsive grid alignment, and card helpers."""

from __future__ import annotations

import html

import streamlit as st

from src.config import THEME


def inject_luma_styles(reduced_motion: bool = False) -> None:
    """Inject global CSS for LUMA's midnight navy, deep indigo, and warm gold design system."""
    motion_class = "luma-reduced-motion" if reduced_motion else ""
    anim_rule = "animation: none !important; transition: none !important;" if reduced_motion else ""

    css = f"""
    <style>
    :root {{
        --luma-bg: {THEME['background']};
        --luma-sidebar: {THEME['sidebar']};
        --luma-indigo: {THEME['indigo']};
        --luma-card: {THEME['card']};
        --luma-card-solid: {THEME['card_solid']};
        --luma-card-elevated: {THEME['card_elevated']};
        --luma-border: {THEME['border']};
        --luma-primary: {THEME['primary']};
        --luma-primary-hover: {THEME['primary_hover']};
        --luma-glow: {THEME['primary_glow']};
        --luma-soft: {THEME['primary_soft']};
        --luma-text: {THEME['text']};
        --luma-text-sec: {THEME['text_secondary']};
        --luma-success: {THEME['success']};
        --luma-danger: {THEME['danger']};
        --luma-info: {THEME['info']};
    }}

    html, body, [class*="css"] {{
        font-family: 'Segoe UI', system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
        color: var(--luma-text);
    }}

    code, pre {{
        font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    }}

    /* Quiet midnight navy night sky with subtle radial indigo glow & sparse CSS star field */
    .stApp {{
        background-color: var(--luma-bg);
        background-image:
            radial-gradient(1.5px 1.5px at 8% 14%, rgba(244, 247, 255, 0.30), transparent),
            radial-gradient(1px 1px at 19% 42%, rgba(182, 195, 223, 0.24), transparent),
            radial-gradient(1.5px 1.5px at 31% 18%, rgba(255, 182, 83, 0.20), transparent),
            radial-gradient(1px 1px at 47% 9%, rgba(244, 247, 255, 0.24), transparent),
            radial-gradient(1.5px 1.5px at 64% 22%, rgba(182, 195, 223, 0.26), transparent),
            radial-gradient(1px 1px at 78% 11%, rgba(244, 247, 255, 0.26), transparent),
            radial-gradient(1.5px 1.5px at 91% 28%, rgba(255, 182, 83, 0.18), transparent),
            radial-gradient(1px 1px at 14% 76%, rgba(182, 195, 223, 0.20), transparent),
            radial-gradient(1.5px 1.5px at 56% 84%, rgba(244, 247, 255, 0.20), transparent),
            radial-gradient(1px 1px at 86% 74%, rgba(182, 195, 223, 0.22), transparent),
            radial-gradient(circle at 82% 10%, rgba(20, 38, 86, 0.56), transparent 44%),
            radial-gradient(circle at 14% 88%, rgba(20, 38, 86, 0.40), transparent 46%);
        color: var(--luma-text);
        overflow-x: hidden;
    }}

    /* Header clearance so fixed toolbar never overlaps page headings */
    header[data-testid="stHeader"] {{
        height: 3.15rem;
        background: rgba(6, 13, 32, 0.86);
        backdrop-filter: blur(10px);
        border-bottom: 1px solid rgba(116, 160, 255, 0.16);
    }}

    .main .block-container,
    [data-testid="stMainBlockContainer"] {{
        padding-top: 3.85rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 1360px;
        animation: lumaPageEnter 280ms ease-out;
    }}

    h1, h2, h3, h4, div[data-testid="stVerticalBlockBorderWrapper"] {{
        scroll-margin-top: 4.5rem;
    }}

    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
        color: var(--luma-text-sec);
    }}

    /* Sidebar layout, scrolling, and consistent button alignment */
    section[data-testid="stSidebar"] {{
        background: linear-gradient(180deg, #08122B 0%, #050B1B 100%);
        border-right: 1px solid var(--luma-border);
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
        overflow-y: auto;
        padding-top: 1rem;
        padding-bottom: 1.5rem;
    }}

    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
        gap: 0.4rem !important;
    }}

    section[data-testid="stSidebar"] .stButton > button {{
        width: 100%;
        min-height: 42px;
        height: 42px;
        display: flex;
        align-items: center;
        justify-content: flex-start;
        text-align: left;
        background: transparent;
        color: var(--luma-text-sec);
        border: 1px solid transparent;
        border-radius: 12px;
        padding: 0.45rem 0.85rem;
        font-weight: 500;
        font-size: 0.92rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        transition: transform 180ms ease, background-color 180ms ease, border-color 180ms ease, color 180ms ease;
    }}

    section[data-testid="stSidebar"] .stButton > button:hover {{
        background: rgba(20, 38, 86, 0.65);
        color: var(--luma-text);
        border-color: rgba(116, 160, 255, 0.35);
        transform: translateX(2px);
    }}

    section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
        background: linear-gradient(90deg, rgba(255, 182, 83, 0.22), rgba(20, 38, 86, 0.78));
        color: #FFFFFF;
        border: 1px solid rgba(255, 182, 83, 0.85);
        box-shadow: 0 0 18px rgba(255, 182, 83, 0.16), inset 3px 0 0 #FFB653;
        font-weight: 700;
    }}

    /* Native inputs, selectboxes, expanders & tabs */
    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] > div,
    textarea {{
        background-color: rgba(14, 28, 66, 0.70) !important;
        border-color: var(--luma-border) !important;
        color: var(--luma-text) !important;
        border-radius: 10px !important;
    }}

    details[data-testid="stExpander"] {{
        background: rgba(14, 28, 66, 0.56);
        border: 1px solid var(--luma-border);
        border-radius: 16px;
    }}

    button[data-baseweb="tab"] {{
        color: var(--luma-text-sec) !important;
    }}

    button[data-baseweb="tab"][aria-selected="true"] {{
        color: var(--luma-primary) !important;
        border-bottom-color: var(--luma-primary) !important;
    }}

    /* Action buttons (minimum 44px touch target, 180ms hover transition) */
    .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
        border-radius: 12px;
        border: 1px solid var(--luma-border);
        background: rgba(20, 38, 86, 0.72);
        color: var(--luma-text);
        font-weight: 500;
        min-height: 44px;
        padding: 0.5rem 0.95rem;
        transition: transform 180ms ease, border-color 180ms ease, color 180ms ease, box-shadow 180ms ease, background-color 180ms ease;
    }}

    .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
        border-color: var(--luma-primary);
        color: var(--luma-primary);
        background: rgba(20, 38, 86, 0.94);
        box-shadow: 0 4px 16px rgba(255, 182, 83, 0.18);
    }}

    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
        background: linear-gradient(135deg, #FFB653 0%, #E59424 100%);
        color: #060D20;
        border: 1px solid #FFB653;
        font-weight: 700;
    }}

    .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
        background: linear-gradient(135deg, #FFC875 0%, #F09F2E 100%);
        color: #060D20;
        box-shadow: 0 0 22px rgba(255, 182, 83, 0.42);
    }}

    /* Accessible keyboard focus indicator (without duplicate inner outlines) */
    button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, a:focus-visible {{
        outline: 2px solid #FFB653 !important;
        outline-offset: 2px !important;
    }}

    /* Consistent grid row spacing and equal-height cards on desktop */
    [data-testid="stMain"] [data-testid="stHorizontalBlock"] {{
        gap: 18px !important;
        align-items: stretch !important;
    }}

    @media (min-width: 769px) {{
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
            display: flex;
            flex-direction: column;
        }}
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{
            flex: 1 1 auto;
            display: flex;
            flex-direction: column;
        }}
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] div[data-testid="stVerticalBlockBorderWrapper"] {{
            flex: 1 1 auto;
            height: 100%;
        }}
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] [data-testid="stElementContainer"]:has(.luma-kpi),
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] [data-testid="stMarkdownContainer"]:has(.luma-kpi) {{
            flex: 1 1 auto;
            display: flex;
            flex-direction: column;
            height: 100%;
        }}
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] [data-testid="stMarkdownContainer"]:has(.luma-kpi) > div {{
            flex: 1 1 auto;
            display: flex;
            flex-direction: column;
            height: 100%;
        }}
    }}

    /* Translucent blue panels with fine blue borders & 20-24px padding */
    div[data-testid="stVerticalBlockBorderWrapper"] {{
        background: linear-gradient(160deg, rgba(16, 32, 74, 0.76) 0%, rgba(10, 20, 48, 0.80) 100%);
        backdrop-filter: blur(8px);
        border: 1px solid var(--luma-border) !important;
        border-radius: 16px !important;
        padding: 20px 22px !important;
        transition: transform 250ms ease, border-color 250ms ease, box-shadow 250ms ease;
    }}

    div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
        border-color: rgba(255, 182, 83, 0.45) !important;
        box-shadow: 0 10px 26px rgba(3, 8, 22, 0.55), 0 0 18px rgba(255, 182, 83, 0.08);
    }}

    /* Hero banner container */
    .st-key-luma_banner {{
        background:
            radial-gradient(circle at 78% 50%, rgba(255, 182, 83, 0.14), transparent 44%),
            linear-gradient(112deg, rgba(20, 38, 86, 0.88) 0%, rgba(10, 21, 52, 0.86) 58%, rgba(6, 13, 32, 0.92) 100%);
        border: 1px solid rgba(116, 160, 255, 0.34) !important;
        border-radius: 16px !important;
        box-shadow: 0 14px 34px rgba(3, 8, 22, 0.55);
    }}

    .st-key-luma_banner [data-testid="stImage"] {{
        display: flex;
        justify-content: center;
        align-items: center;
        mix-blend-mode: screen;
        animation: lumaBookFloat 5s ease-in-out infinite;
        will-change: transform;
    }}

    .st-key-luma_banner [data-testid="stImage"] img {{
        max-width: 100%;
        height: auto;
        object-fit: contain;
        border-radius: 14px;
        mix-blend-mode: screen;
        mask-image: radial-gradient(ellipse 60% 60% at center, black 35%, rgba(0, 0, 0, 0.55) 60%, transparent 88%);
        -webkit-mask-image: radial-gradient(ellipse 60% 60% at center, black 35%, rgba(0, 0, 0, 0.55) 60%, transparent 88%);
    }}

    /* Standalone HTML-only summary cards */
    .luma-card {{
        background: linear-gradient(160deg, rgba(16, 32, 74, 0.76) 0%, rgba(10, 20, 48, 0.80) 100%);
        border: 1px solid var(--luma-border);
        border-radius: 16px;
        padding: 20px 22px;
        margin-bottom: 16px;
        transition: transform 250ms ease, border-color 250ms ease, box-shadow 250ms ease;
    }}

    .luma-card:hover {{
        border-color: rgba(255, 182, 83, 0.45);
        box-shadow: 0 8px 24px rgba(3, 8, 22, 0.5);
    }}

    .luma-kpi {{
        background: linear-gradient(160deg, rgba(16, 32, 74, 0.76) 0%, rgba(10, 20, 48, 0.80) 100%);
        border: 1px solid var(--luma-border);
        border-radius: 16px;
        padding: 20px;
        min-height: 122px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        transition: transform 250ms ease, border-color 250ms ease;
    }}

    .luma-kpi:hover {{
        transform: translateY(-2px);
        border-color: rgba(255, 182, 83, 0.55);
    }}

    .luma-kpi-label {{
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--luma-text-sec);
        margin-bottom: 0.35rem;
    }}

    .luma-kpi-value {{
        font-size: 1.85rem;
        font-weight: 700;
        color: var(--luma-text);
        line-height: 1.15;
    }}

    .luma-kpi-sub {{
        font-size: 0.82rem;
        color: var(--luma-primary);
        margin-top: 0.35rem;
    }}

    .luma-badge {{
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        background: var(--luma-soft);
        color: var(--luma-primary);
        border: 1px solid rgba(255, 182, 83, 0.38);
    }}

    .luma-badge-info {{
        background: rgba(96, 165, 250, 0.16);
        color: #93C5FD;
        border-color: rgba(96, 165, 250, 0.38);
    }}

    .luma-badge-success {{
        background: rgba(34, 197, 94, 0.14);
        color: #4ADE80;
        border-color: rgba(34, 197, 94, 0.35);
    }}

    .luma-badge-warn {{
        background: rgba(239, 68, 68, 0.14);
        color: #FCA5A5;
        border-color: rgba(239, 68, 68, 0.35);
    }}

    /* Animated progress bar (600ms smooth transition) */
    .luma-progress-track {{
        width: 100%;
        height: 10px;
        border-radius: 999px;
        background: rgba(6, 13, 32, 0.80);
        border: 1px solid rgba(116, 160, 255, 0.20);
        overflow: hidden;
        margin-top: 0.4rem;
    }}

    .luma-progress-fill {{
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #E59424 0%, #FFB653 60%, #FFD28C 100%);
        box-shadow: 0 0 10px rgba(255, 182, 83, 0.42);
        transition: width 600ms cubic-bezier(0.22, 1, 0.36, 1);
    }}

    /* AI Tutor quick-question equal height buttons & clean chat alignment */
    .st-key-tutor_chips_wrap .stButton > button {{
        min-height: 48px;
        height: 100%;
        white-space: normal !important;
        line-height: 1.3;
        text-align: center;
        padding: 0.55rem 0.85rem;
    }}

    [data-testid="stChatMessage"] {{
        background: rgba(14, 28, 66, 0.48);
        border: 1px solid rgba(116, 160, 255, 0.20);
        border-radius: 16px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.65rem;
        gap: 0.75rem;
        align-items: flex-start;
    }}

    [data-testid="stChatMessageAvatarUser"],
    [data-testid="stChatMessageAvatarAssistant"] {{
        flex-shrink: 0;
        width: 34px !important;
        height: 34px !important;
        border-radius: 10px !important;
    }}

    [data-testid="stChatMessageContent"] p {{
        line-height: 1.55;
    }}

    /* Native chat input: single clean focus ring, aligned width, zero message overlap */
    [data-testid="stBottom"] {{
        background: linear-gradient(180deg, rgba(6, 13, 32, 0) 0%, rgba(6, 13, 32, 0.95) 28%);
        padding-top: 0.65rem;
    }}

    [data-testid="stChatInput"] {{
        background: rgba(14, 28, 66, 0.88) !important;
        border: 1px solid rgba(116, 160, 255, 0.32) !important;
        border-radius: 14px !important;
        box-shadow: 0 8px 24px rgba(3, 8, 22, 0.55);
    }}

    [data-testid="stChatInput"]:focus-within {{
        border-color: #FFB653 !important;
        box-shadow: 0 0 0 2px rgba(255, 182, 83, 0.25) !important;
    }}

    [data-testid="stChatInput"] textarea {{
        background: transparent !important;
        border: none !important;
        outline: none !important;
        box-shadow: none !important;
    }}

    [data-testid="stChatInput"] textarea:focus-visible {{
        outline: none !important;
    }}

    /* Pure-CSS LUMA sidebar emblem (no inline SVG in Markdown) */
    .luma-emblem {{
        width: 40px;
        height: 40px;
        border-radius: 12px;
        background: radial-gradient(circle at 35% 30%, rgba(255, 182, 83, 0.28), rgba(20, 38, 86, 0.92));
        border: 1.5px solid rgba(255, 182, 83, 0.72);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.2rem;
        color: #FFB653;
        box-shadow: 0 0 14px rgba(255, 182, 83, 0.25);
        animation: lumaPulse 3.6s ease-in-out infinite;
    }}

    @keyframes lumaPageEnter {{
        from {{ opacity: 0.92; transform: translateY(4px); }}
        to {{ opacity: 1; transform: translateY(0px); }}
    }}

    @keyframes lumaBookFloat {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-6px); }}
    }}

    @keyframes lumaPulse {{
        0%, 100% {{ box-shadow: 0 0 10px rgba(255, 182, 83, 0.25); }}
        50% {{ box-shadow: 0 0 20px rgba(255, 182, 83, 0.55); }}
    }}

    /* Desktop hides mobile quick-nav dropdown; tablet/mobile displays it */
    @media (min-width: 993px) {{
        .st-key-mobile_nav_select {{
            display: none !important;
        }}
    }}

    /* Tablet & zoomed desktop viewports (768px - 1024px): 2 KPI cards per row cleanly */
    @media (max-width: 1080px) {{
        .main .block-container,
        [data-testid="stMainBlockContainer"] {{
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }}
        .st-key-ov_kpi_row [data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap !important;
        }}
        .st-key-ov_kpi_row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
            flex: 1 1 calc(50% - 12px) !important;
            min-width: calc(50% - 12px) !important;
        }}
        .luma-kpi {{
            min-height: 110px;
        }}
        .luma-kpi-value {{
            font-size: 1.55rem;
        }}
    }}

    /* Mobile viewports (320px - 640px): single-column stack, zero overflow */
    @media (max-width: 640px) {{
        .st-key-luma_banner [data-testid="stColumn"]:has([data-testid="stImage"]) {{
            order: -1;
        }}
        .st-key-ov_kpi_row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
            flex: 1 1 100% !important;
            min-width: 100% !important;
        }}
        .main .block-container,
        [data-testid="stMainBlockContainer"] {{
            padding-left: 0.7rem !important;
            padding-right: 0.7rem !important;
            padding-top: 3.6rem !important;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            padding: 16px !important;
        }}
        .luma-kpi-value {{
            font-size: 1.38rem;
        }}
        h1 {{
            font-size: 1.48rem !important;
        }}
        h2 {{
            font-size: 1.24rem !important;
        }}
    }}

    @media (prefers-reduced-motion: reduce) {{
        *, *::before, *::after {{
            animation: none !important;
            transition: none !important;
        }}
    }}

    .{motion_class} *, .luma-reduced-motion-scope * {{
        {anim_rule}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

    if reduced_motion:
        st.markdown(
            "<style>.luma-emblem, .st-key-luma_banner [data-testid='stImage'], .luma-progress-fill, .luma-card, .luma-kpi, [data-testid='stMainBlockContainer'], div[data-testid='stVerticalBlockBorderWrapper'] { animation: none !important; transition: none !important; }</style>",
            unsafe_allow_html=True,
        )


def render_luma_logo_html() -> str:
    """Return pure HTML/CSS wordmark and emblem for LUMA (zero inline SVG)."""
    return """
    <div style="display:flex;align-items:center;gap:12px;padding:2px 0 8px 0;" aria-label="LUMA AI Smart Educational Assistant">
      <div class="luma-emblem" aria-hidden="true">✦</div>
      <div>
        <div style="font-size:1.3rem;font-weight:700;letter-spacing:0.08em;color:#F4F7FF;line-height:1.05;">LUMA</div>
        <div style="font-size:0.70rem;color:#B6C3DF;letter-spacing:0.05em;">AI SMART TUTOR</div>
      </div>
    </div>
    """


def render_kpi_card(label: str, value: str, subtext: str = "") -> str:
    """Return HTML for a single KPI metric card."""
    safe_label = html.escape(label)
    safe_val = html.escape(value)
    safe_sub = html.escape(subtext)
    sub_html = f'<div class="luma-kpi-sub">{safe_sub}</div>' if safe_sub else ""
    return f"""
    <div class="luma-kpi">
      <div class="luma-kpi-label">{safe_label}</div>
      <div class="luma-kpi-value">{safe_val}</div>
      {sub_html}
    </div>
    """


def render_progress_bar(label: str, pct: float, detail: str = "") -> str:
    """Return HTML for an animated progress bar card row."""
    clamped = max(0.0, min(100.0, float(pct)))
    safe_label = html.escape(label)
    safe_detail = html.escape(detail)
    return f"""
    <div style="margin-bottom:0.95rem;">
      <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:0.92rem;gap:8px;flex-wrap:wrap;">
        <span style="font-weight:600;color:#F4F7FF;">{safe_label}</span>
        <span style="color:#FFB653;font-weight:600;white-space:nowrap;">{clamped:.0f}% <span style="color:#B6C3DF;font-weight:400;font-size:0.8rem;">{safe_detail}</span></span>
      </div>
      <div class="luma-progress-track" role="progressbar" aria-valuenow="{clamped:.0f}" aria-valuemin="0" aria-valuemax="100">
        <div class="luma-progress-fill" style="width:{clamped:.1f}%;"></div>
      </div>
    </div>
    """


def render_section_header(title: str, subtitle: str = "", badge: str = "") -> None:
    """Render a consistent header block for each LUMA page."""
    badge_html = f'<span class="luma-badge" style="margin-left:10px;">{html.escape(badge)}</span>' if badge else ""
    sub_html = f'<p style="color:#B6C3DF;margin:0.25rem 0 0 0;font-size:0.95rem;">{html.escape(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f"""
        <div style="margin-bottom:1.1rem;">
          <div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;">
            <h1 style="margin:0;font-size:1.75rem;color:#F4F7FF;">{html.escape(title)}</h1>
            {badge_html}
          </div>
          {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, message: str) -> None:
    """Render a clean empty state card."""
    st.markdown(
        f"""
        <div class="luma-card" style="text-align:center;padding:2rem 1.5rem;border-style:dashed;">
          <div style="font-size:1.85rem;color:#FFB653;margin-bottom:0.4rem;">◈</div>
          <h3 style="margin:0 0 0.4rem 0;color:#F4F7FF;">{html.escape(title)}</h3>
          <p style="margin:0;color:#B6C3DF;max-width:520px;margin-inline:auto;">{html.escape(message)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
