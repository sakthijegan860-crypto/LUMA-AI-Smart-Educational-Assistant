"""LUMA — AI Smart Educational Assistant (Streamlit Entry Point)."""

from __future__ import annotations

import html

import streamlit as st

from src.analytics import calculate_learning_streak, compute_student_analytics
from src.config import APP_NAME, APP_TAGLINE, NAV_ITEMS, TASK_ID
from src.data_store import get_student, load_curriculum, load_questions
from src.nlp_tutor import OfflineTutorEngine
from src.recommender import ContentRecommender
from src.ui.intro import render_intro
from src.ui.pages import (
    render_ai_tutor,
    render_analytics,
    render_overview,
    render_quizzes,
    render_resources,
    render_settings,
    render_student_profile,
    render_study_plan,
    render_teacher_view,
)
from src.ui.styles import inject_luma_styles, render_luma_logo_html


@st.cache_data(show_spinner=False)
def get_cached_curriculum() -> dict:
    """Cache immutable curriculum content across reruns."""
    return load_curriculum()


@st.cache_data(show_spinner=False)
def get_cached_questions() -> list:
    """Cache immutable MCQ question bank across reruns."""
    return load_questions()


@st.cache_resource(show_spinner=False)
def get_cached_tutor_engine() -> OfflineTutorEngine:
    """Cache reusable TF-IDF + NLTK tutor engine once per process."""
    return OfflineTutorEngine(get_cached_curriculum())


@st.cache_resource(show_spinner=False)
def get_cached_recommender() -> ContentRecommender:
    """Cache reusable TF-IDF content recommender once per process."""
    return ContentRecommender(get_cached_curriculum())


def _inject_keyboard_navigation(enabled: bool) -> None:
    """Bind number keys 1-9 to sidebar navigation buttons without interfering with inputs."""
    if not enabled:
        return
    st.html(
        """
        <script>
        (function() {
          try {
            const doc = (window.parent && window.parent.document) ? window.parent.document : document;
            if (doc.__lumaKeysBound) return;
            doc.__lumaKeysBound = true;
            doc.addEventListener('keydown', function(e) {
              const t = e.target;
              const tag = (t && t.tagName) ? t.tagName.toLowerCase() : '';
              if (tag === 'input' || tag === 'textarea' || tag === 'select' || (t && t.isContentEditable)) return;
              if (t && t.closest && t.closest('[role="radiogroup"], [role="listbox"], [data-baseweb="select"]')) return;
              if (e.altKey || e.ctrlKey || e.metaKey) return;
              const num = parseInt(e.key, 10);
              if (num >= 1 && num <= 9) {
                const buttons = doc.querySelectorAll('section[data-testid="stSidebar"] .stButton button');
                if (buttons && buttons[num - 1]) {
                  buttons[num - 1].click();
                }
              }
            });
          } catch (err) {}
        })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def _sync_mobile_navigation() -> None:
    """Synchronize mobile quick-navigation dropdown changes into current_page."""
    selected = st.session_state.get("mobile_nav_select")
    if selected:
        st.session_state["current_page"] = selected
        try:
            st.query_params["page"] = selected
        except Exception:
            pass


def main() -> None:
    st.set_page_config(
        page_title=f"{APP_NAME} — {APP_TAGLINE}",
        page_icon="✦",
        layout="wide",
        initial_sidebar_state="auto",
    )

    nav_ids = [item["id"] for item in NAV_ITEMS]

    if "learner_id" not in st.session_state:
        qp_student = st.query_params.get("student") if hasattr(st, "query_params") else None
        if qp_student:
            try:
                get_student(str(qp_student))
                st.session_state["learner_id"] = str(qp_student)
            except KeyError:
                pass

    student = get_student(st.session_state.get("learner_id"))
    st.session_state["learner_id"] = student["student_id"]
    reduced_motion = bool(student.get("settings", {}).get("reduced_motion", False))

    # Show only the full-screen startup intro on a fresh Streamlit session
    if "intro_seen" not in st.session_state:
        st.session_state["intro_seen"] = False

    if not st.session_state["intro_seen"]:
        render_intro(reduced_motion=reduced_motion)
        return

    # Recover destination page from query parameters once inside the active session
    if "current_page" not in st.session_state:
        qp_page = st.query_params.get("page") if hasattr(st, "query_params") else None
        st.session_state["current_page"] = qp_page if qp_page in nav_ids else "Overview"

    shortcuts_enabled = bool(student.get("settings", {}).get("keyboard_shortcuts", True))
    inject_luma_styles(reduced_motion=reduced_motion)

    curriculum = get_cached_curriculum()
    questions = get_cached_questions()

    streak = calculate_learning_streak(student)
    analytics_brief = compute_student_analytics(student)

    # ---------------- Sidebar Navigation ----------------
    with st.sidebar:
        st.markdown(render_luma_logo_html(), unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="luma-card" style="padding:0.75rem 0.9rem;margin-bottom:0.9rem;">
              <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:36px;height:36px;border-radius:10px;background:rgba(255,182,83,0.18);border:1px solid #FFB653;display:flex;align-items:center;justify-content:center;font-weight:700;color:#FFB653;">
                  {html.escape(student.get('avatar_initials', 'SK'))}
                </div>
                <div style="min-width:0;">
                  <div style="font-weight:600;color:#F4F7FF;font-size:0.92rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {html.escape(student['name'])}
                  </div>
                  <div style="color:#B6C3DF;font-size:0.75rem;">
                    🔥 {streak}d streak • {analytics_brief['course_completion_pct']:.0f}% done
                  </div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        current_page = st.session_state["current_page"]
        for item in NAV_ITEMS:
            is_active = current_page == item["id"]
            shortcut_hint = f"  [{item['shortcut']}]" if shortcuts_enabled else ""
            label = f"{item['icon']}  {item['label']}{shortcut_hint}"
            if st.button(
                label,
                key=f"nav_{item['id']}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["current_page"] = item["id"]
                try:
                    st.query_params["page"] = item["id"]
                except Exception:
                    pass
                st.rerun()

        st.markdown("---")
        st.caption(f"Task ID: {TASK_ID} • Midnight Book Edition")

    # ---------------- Responsive Mobile Quick Navigation ----------------
    if st.session_state.get("mobile_nav_select") != st.session_state["current_page"]:
        st.session_state["mobile_nav_select"] = st.session_state["current_page"]
    st.selectbox(
        "Quick Navigation",
        options=nav_ids,
        key="mobile_nav_select",
        on_change=_sync_mobile_navigation,
        label_visibility="collapsed",
    )

    _inject_keyboard_navigation(shortcuts_enabled)

    # ---------------- Route Active Page (lazy-loading NLP engines only where needed) ----------------
    page = st.session_state["current_page"]
    page_slug = page.lower().replace(" ", "_")
    with st.container(key="luma_app_root"):
        with st.container(key=f"luma_page_{page_slug}"):
            if page == "Overview":
                render_overview(student, curriculum, questions, get_cached_recommender())
            elif page == "AI Tutor":
                render_ai_tutor(student, curriculum, questions, get_cached_tutor_engine())
            elif page == "Quizzes":
                render_quizzes(student, questions)
            elif page == "Study Plan":
                render_study_plan(student, curriculum, questions)
            elif page == "Resources":
                render_resources(student, curriculum, questions, get_cached_recommender())
            elif page == "Analytics":
                render_analytics(student)
            elif page == "Teacher View":
                render_teacher_view()
            elif page == "Student Profile":
                render_student_profile(student)
            elif page == "Settings":
                render_settings(student)
            else:
                render_overview(student, curriculum, questions, get_cached_recommender())


if __name__ == "__main__":
    main()
