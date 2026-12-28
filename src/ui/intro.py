"""Full-screen midnight startup intro page for LUMA."""

from __future__ import annotations

import html

import streamlit as st

from src.config import APP_NAME, APP_TAGLINE, PROJECT_ROOT


def _enter_luma() -> None:
    """One-click callback that dismisses the intro for this session and opens Overview."""
    st.session_state["intro_seen"] = True
    st.session_state["current_page"] = "Overview"
    st.session_state["mobile_nav_select"] = "Overview"
    try:
        st.query_params["page"] = "Overview"
    except Exception:
        pass


def _inject_intro_styles(reduced_motion: bool = False) -> None:
    """Inject midnight starry sky CSS and hide sidebar/toolbar while intro is active."""
    anim_override = (
        """
        .luma-intro-reveal, .st-key-intro_book_box [data-testid="stImage"] {
            animation: none !important;
            transition: none !important;
        }
        """
        if reduced_motion
        else ""
    )

    st.markdown(
        f"""
        <style>
        /* Hide sidebar, collapse toggle, and top toolbar only while intro is visible */
        section[data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        header[data-testid="stHeader"],
        [data-testid="stToolbar"] {{
            display: none !important;
        }}

        .stApp {{
            background-color: #060D20;
            background-image:
                radial-gradient(2px 2px at 10% 18%, rgba(244, 247, 255, 0.72), transparent),
                radial-gradient(1.5px 1.5px at 22% 35%, rgba(182, 195, 223, 0.58), transparent),
                radial-gradient(2px 2px at 34% 12%, rgba(255, 182, 83, 0.65), transparent),
                radial-gradient(1.5px 1.5px at 48% 24%, rgba(244, 247, 255, 0.62), transparent),
                radial-gradient(2px 2px at 63% 14%, rgba(182, 195, 223, 0.68), transparent),
                radial-gradient(1.5px 1.5px at 76% 29%, rgba(244, 247, 255, 0.62), transparent),
                radial-gradient(2px 2px at 89% 19%, rgba(255, 182, 83, 0.60), transparent),
                radial-gradient(1.5px 1.5px at 15% 74%, rgba(182, 195, 223, 0.50), transparent),
                radial-gradient(1.5px 1.5px at 29% 86%, rgba(244, 247, 255, 0.52), transparent),
                radial-gradient(2px 2px at 72% 81%, rgba(255, 182, 83, 0.45), transparent),
                radial-gradient(1.5px 1.5px at 88% 72%, rgba(182, 195, 223, 0.55), transparent),
                radial-gradient(circle at 50% 48%, rgba(255, 182, 83, 0.16), transparent 36%),
                radial-gradient(circle at 50% 35%, rgba(20, 38, 86, 0.85), rgba(6, 13, 32, 0.98) 72%);
            color: #F4F7FF;
            overflow-x: hidden;
        }}

        [data-testid="stMainBlockContainer"] {{
            max-width: 820px !important;
            min-height: 100vh;
            padding-top: clamp(1rem, 4vh, 3rem) !important;
            padding-bottom: clamp(1rem, 3vh, 2.5rem) !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }}

        .luma-intro-reveal {{
            text-align: center;
            animation: lumaIntroFade 360ms ease-out both;
        }}

        .luma-intro-wordmark {{
            font-size: clamp(2.5rem, 6.2vw, 4.4rem);
            font-weight: 800;
            letter-spacing: 0.22em;
            padding-left: 0.22em;
            color: #F4F7FF;
            line-height: 1.05;
            margin: 0.2rem 0 0.35rem 0;
            text-shadow: 0 0 28px rgba(116, 160, 255, 0.35), 0 0 42px rgba(255, 182, 83, 0.18);
        }}

        .luma-intro-subtitle {{
            font-size: clamp(0.95rem, 2.2vw, 1.2rem);
            color: #B6C3DF;
            letter-spacing: 0.08em;
            margin: 0 0 clamp(0.6rem, 2vh, 1.25rem) 0;
            font-weight: 500;
        }}

        .luma-intro-pill {{
            display: inline-block;
            padding: 0.24rem 0.85rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.12em;
            color: #FFB653;
            background: rgba(20, 38, 86, 0.72);
            border: 1px solid rgba(116, 160, 255, 0.32);
            margin-bottom: 0.45rem;
        }}

        .st-key-intro_book_box,
        .st-key-intro_book_box [data-testid="stElementContainer"],
        .st-key-intro_book_box [data-testid="stImage"] {{
            width: 100% !important;
            display: flex !important;
            justify-content: center !important;
            align-items: center !important;
        }}

        .st-key-intro_book_box [data-testid="stImage"] {{
            animation: lumaIntroFloat 5s ease-in-out infinite;
            mix-blend-mode: screen;
            will-change: transform;
        }}

        .st-key-intro_book_box [data-testid="stImage"] img {{
            max-width: min(440px, 88vw) !important;
            max-height: clamp(160px, 34vh, 300px) !important;
            width: auto !important;
            height: auto !important;
            margin-inline: auto !important;
            object-fit: contain;
            mix-blend-mode: screen;
            mask-image: radial-gradient(ellipse 60% 60% at center, black 35%, rgba(0, 0, 0, 0.55) 60%, transparent 88%);
            -webkit-mask-image: radial-gradient(ellipse 60% 60% at center, black 35%, rgba(0, 0, 0, 0.55) 60%, transparent 88%);
        }}

        /* Warm gold primary CTA button */
        .st-key-intro_start_btn button {{
            background: linear-gradient(135deg, #FFB653 0%, #E59424 100%) !important;
            color: #060D20 !important;
            border: 1px solid #FFD28C !important;
            border-radius: 999px !important;
            padding: 0.72rem 2.1rem !important;
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.03em !important;
            min-height: 48px !important;
            box-shadow: 0 8px 28px rgba(255, 182, 83, 0.30) !important;
            transition: transform 180ms ease, box-shadow 180ms ease, filter 180ms ease !important;
        }}

        .st-key-intro_start_btn button:hover {{
            transform: translateY(-2px);
            filter: brightness(1.06);
            box-shadow: 0 12px 34px rgba(255, 182, 83, 0.48) !important;
        }}

        .st-key-intro_start_btn button:focus-visible {{
            outline: 2px solid #F4F7FF !important;
            outline-offset: 3px !important;
            box-shadow: 0 0 0 5px rgba(255, 182, 83, 0.42) !important;
        }}

        @keyframes lumaIntroFade {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0px); }}
        }}

        @keyframes lumaIntroFloat {{
            0%, 100% {{ transform: translateY(0px); }}
            50% {{ transform: translateY(-8px); }}
        }}

        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation: none !important;
                transition: none !important;
            }}
        }}

        {anim_override}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_intro(reduced_motion: bool = False) -> None:
    """Render the centered midnight startup page with LUMA wordmark, book image, and Start CTA."""
    _inject_intro_styles(reduced_motion=reduced_motion)

    with st.container(key="luma_intro_root"):
        st.markdown(
            f"""
            <div class="luma-intro-reveal">
              <span class="luma-intro-pill">OFFLINE ADAPTIVE LEARNING</span>
              <h1 class="luma-intro-wordmark">{html.escape(APP_NAME)}</h1>
              <p class="luma-intro-subtitle">{html.escape(APP_TAGLINE)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        _, book_col, _ = st.columns([0.5, 3.0, 0.5])
        with book_col:
            with st.container(key="intro_book_box"):
                book_image = PROJECT_ROOT / "assets" / "luma-book.png"
                if book_image.is_file():
                    st.image(str(book_image), width="stretch")
                else:
                    st.info("LUMA cover artwork is unavailable (`assets/luma-book.png` not found). You can still start learning below.")

        st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

        _, btn_col, _ = st.columns([1.15, 1.7, 1.15])
        with btn_col:
            st.button(
                "Start learning  →",
                key="intro_start_btn",
                type="primary",
                width="stretch",
                on_click=_enter_luma,
            )
