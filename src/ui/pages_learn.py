"""Primary student learning pages: Overview, AI Tutor, Quizzes, Study Plan, Resources."""

from __future__ import annotations

import html
import time
from datetime import date
from typing import Any

import streamlit as st

from src.analytics import build_weekly_performance_chart, compute_student_analytics
from src.config import (
    DIFFICULTIES,
    PROJECT_ROOT,
    RESOURCE_TYPES,
    SUBJECT_TOPICS,
    get_all_topic_keys,
    split_topic_key,
)
from src.data_store import (
    get_topic_by_key,
    mark_resource_completed,
    record_activity,
    toggle_topic_completion,
)
from src.nlp_tutor import OfflineTutorEngine, ask_and_save, clear_student_tutor_history
from src.quiz_engine import (
    DuplicateSubmissionError,
    determine_adaptive_difficulty,
    generate_quiz,
    submit_quiz,
)
from src.recommender import ContentRecommender
from src.reports import generate_csv_report, generate_txt_report
from src.study_plan import (
    compute_study_plan_progress,
    day_label,
    ensure_study_plan,
    is_study_plan_expired,
    set_study_task_status,
)
from src.ui.styles import (
    render_empty_state,
    render_kpi_card,
    render_progress_bar,
    render_section_header,
)


PLOTLY_CLEAN_CONFIG = {"displayModeBar": False, "responsive": True}


def _pluralize(count: int, singular: str, plural: str | None = None) -> str:
    """Format singular/plural nouns cleanly (e.g. '1 Day' vs '2 Days')."""
    form = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {form}"


def _navigate_to(page: str) -> None:
    st.session_state["current_page"] = page
    try:
        st.query_params["page"] = page
    except Exception:
        pass
    st.rerun()


def _launch_targeted_quiz(
    student: dict[str, Any],
    questions: list[dict[str, Any]],
    subject: str,
    topic: str,
    difficulty: str = "Adaptive",
    count: int = 4,
) -> None:
    quiz = generate_quiz(
        student=student,
        subject=subject,
        topic=topic,
        difficulty_mode=difficulty,
        count=count,
        questions=questions,
    )
    st.session_state["active_quiz"] = quiz
    st.session_state["quiz_answers"] = {}
    st.session_state["quiz_q_idx"] = 0
    st.session_state["quiz_started_at"] = time.time()
    st.session_state["last_quiz_result"] = None
    _navigate_to("Quizzes")


def _find_resume_topic_key(student: dict[str, Any]) -> str:
    """Choose active topic if incomplete, otherwise the next incomplete curriculum topic."""
    completed = set(student.get("completed_topics", []))
    active = student.get("active_topic_key", "")
    all_keys = get_all_topic_keys()
    if active and active not in completed and active in all_keys:
        return active
    for key in all_keys:
        if key not in completed:
            return key
    return active or (all_keys[0] if all_keys else "")


def _open_resource_in_hub(topic_key: str, resource_id: str | None = None) -> None:
    """Focus a specific topic and optional resource ID in the Resources hub."""
    st.session_state["resource_focus_topic_key"] = topic_key
    st.session_state["resource_focus_id"] = resource_id
    # Sync lesson selector keys so selectboxes open on the exact topic
    subj, topic = split_topic_key(topic_key)
    st.session_state["res_les_subj"] = subj
    st.session_state["res_les_topic"] = topic
    _navigate_to("Resources")


# ==============================================================================
# 1. OVERVIEW (STUDENT DASHBOARD)
# ==============================================================================

def render_overview(
    student: dict[str, Any],
    curriculum: dict[str, Any],
    questions: list[dict[str, Any]],
    recommender: ContentRecommender,
) -> None:
    analytics = compute_student_analytics(student)
    plan = ensure_study_plan(student["student_id"])
    resume_key = _find_resume_topic_key(student)
    resume_subj, resume_topic = split_topic_key(resume_key)
    resume_meta = get_topic_by_key(resume_key, curriculum) or {}

    # Top welcome header + quick report export buttons
    head_left, head_right = st.columns([3, 1.35], vertical_alignment="center")
    with head_left:
        streak_lbl = _pluralize(analytics["learning_streak"], "Day")
        st.markdown(
            f"""
            <div style="margin-bottom:0.25rem;">
              <span class="luma-badge">STREAK: {streak_lbl.upper()}</span>
              <span class="luma-badge luma-badge-info" style="margin-left:6px;">{html.escape(student.get('program', ''))}</span>
              <h1 style="margin:0.45rem 0 0.15rem 0;font-size:2rem;color:#F4F7FF;">
                Welcome back, {html.escape(student['name'])}
              </h1>
              <p style="margin:0;color:#B6C3DF;font-size:0.95rem;">
                Pick up your lesson or test what you remember — all stats update live from your history.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with head_right:
        exp_c1, exp_c2 = st.columns(2)
        with exp_c1:
            st.download_button(
                "Export TXT",
                data=generate_txt_report(student),
                file_name=f"luma_report_{student['student_id']}.txt",
                mime="text/plain",
                width="stretch",
                key="ov_export_txt",
            )
        with exp_c2:
            st.download_button(
                "Export CSV",
                data=generate_csv_report(student),
                file_name=f"luma_report_{student['student_id']}.csv",
                mime="text/csv",
                width="stretch",
                key="ov_export_csv",
            )

    # Continue Learning Hero Banner with local PNG book asset
    with st.container(border=True, key="luma_banner"):
        hero_txt, hero_art = st.columns([1.22, 1], vertical_alignment="center")
        with hero_txt:
            st.markdown(
                f"""
                <span class="luma-badge">CONTINUE LEARNING</span>
                <h2 style="margin:0.5rem 0 0.35rem 0;color:#F4F7FF;font-size:1.55rem;">
                  {html.escape(resume_subj)} — {html.escape(resume_topic)}
                </h2>
                <p style="color:#B6C3DF;margin:0 0 1rem 0;line-height:1.55;">
                  {html.escape(resume_meta.get('summary', 'Pick up your next priority lesson with worked examples and adaptive practice.'))}
                </p>
                """,
                unsafe_allow_html=True,
            )
            b1, b2, b3 = st.columns([1.15, 1.15, 1.05])
            with b1:
                if st.button("▶ Resume Lesson", type="primary", width="stretch", key="ov_resume_btn"):
                    _open_resource_in_hub(resume_key, None)
            with b2:
                if st.button("✦ Ask AI Tutor", width="stretch", key="ov_tutor_btn"):
                    st.session_state["tutor_prefill_query"] = f"Explain {resume_topic} in {resume_subj}"
                    _navigate_to("AI Tutor")
            with b3:
                if st.button("◎ Quick Quiz", width="stretch", key="ov_quick_quiz_btn"):
                    _launch_targeted_quiz(student, questions, resume_subj, resume_topic)
        with hero_art:
            book_image = PROJECT_ROOT / "assets" / "luma-book.png"
            if book_image.is_file():
                st.image(str(book_image), width="stretch")
            else:
                st.warning("Book image is unavailable (missing assets/luma-book.png).")

    # Row 3: Dynamic KPI strip
    with st.container(key="ov_kpi_row"):
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            avg_label = f"{analytics['average_score']}%" if analytics["total_quizzes"] > 0 else "—"
            quiz_sub = _pluralize(analytics["total_quizzes"], "Quiz", "Quizzes") + " taken"
            st.markdown(
                render_kpi_card("Average Quiz Score", avg_label, quiz_sub),
                unsafe_allow_html=True,
            )
        with k2:
            st.markdown(
                render_kpi_card(
                    "Completed Lessons",
                    f"{analytics['completed_lessons']} / {analytics['total_lessons']}",
                    f"{analytics['course_completion_pct']}% curriculum mastery",
                ),
                unsafe_allow_html=True,
            )
        with k3:
            st.markdown(
                render_kpi_card(
                    "Learning Streak",
                    _pluralize(analytics["learning_streak"], "Day"),
                    f"Goal: {student['settings']['daily_goal_minutes']} min/day",
                ),
                unsafe_allow_html=True,
            )
        with k4:
            acc_label = f"{analytics['accuracy_pct']}%" if analytics["total_questions_answered"] > 0 else "—"
            weak_hint = (
                f"Focus: {analytics['weakest_topics'][0]['topic']}"
                if analytics["weakest_topics"]
                else "No flagged topics"
            )
            st.markdown(
                render_kpi_card("Question Accuracy", acc_label, weak_hint),
                unsafe_allow_html=True,
            )

    # Row 4: Weekly Performance Graph + Subject Progress
    col_chart, col_prog = st.columns([1.45, 1.0])
    with col_chart:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.15rem;'>Weekly Study & Quiz Performance</h3>", unsafe_allow_html=True)
            fig = build_weekly_performance_chart(analytics["weekly_df"], height=340)
            st.plotly_chart(fig, width="stretch", config=PLOTLY_CLEAN_CONFIG, key="ov_weekly_chart")

    with col_prog:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.85rem 0;font-size:1.15rem;'>Subject Progress</h3>", unsafe_allow_html=True)
            for _, row in analytics["subject_df"].iterrows():
                done_cnt = int(row["Completed Topics"])
                tot_cnt = int(row["Total Topics"])
                lesson_word = "Lesson" if tot_cnt == 1 else "Lessons"
                detail = f"({done_cnt}/{tot_cnt} {lesson_word})"
                st.markdown(render_progress_bar(row["Subject"], row["Completion %"], detail), unsafe_allow_html=True)
            if st.button("View Full Analytics →", width="stretch", key="ov_more_analytics"):
                _navigate_to("Analytics")

    # Row 5: Today's Study Plan + Recommended Resources
    col_plan, col_rec = st.columns([1.05, 1.35])
    with col_plan:
        with st.container(border=True):
            today_iso = date.today().isoformat()
            today_day = next((d for d in plan.get("days", []) if d.get("date") == today_iso), None)
            st.markdown("<h3 style='margin:0 0 0.4rem 0;font-size:1.15rem;'>Today's Study Plan</h3>", unsafe_allow_html=True)
            if today_day:
                st.markdown(
                    f"<p style='color:#B6C3DF;font-size:0.88rem;margin:0 0 0.6rem 0;'>"
                    f"Focus: <strong style='color:#FFB653;'>{html.escape(today_day['subject'])} :: {html.escape(today_day['topic'])}</strong> "
                    f"({today_day['duration_minutes']} min)</p>",
                    unsafe_allow_html=True,
                )
                for task in today_day.get("tasks", []):
                    checked = st.checkbox(
                        f"[{task['kind']}] {task['title']} ({task['duration_minutes']} min)",
                        value=bool(task.get("completed", False)),
                        key=f"ov_task_{task['task_id']}",
                    )
                    if checked != bool(task.get("completed", False)):
                        set_study_task_status(
                            student["student_id"],
                            today_day["day_number"],
                            task["task_id"],
                            checked,
                        )
                        st.rerun()
            else:
                st.info("Your previous 7-day plan has ended. Generate a fresh week starting today.")
                if st.button("↻ Generate This Week's Plan", type="primary", width="stretch", key="ov_regen_today_plan"):
                    ensure_study_plan(student["student_id"], force_regenerate=True)
                    st.rerun()
            if st.button("Open 7-Day Study Plan →", width="stretch", key="ov_open_plan"):
                _navigate_to("Study Plan")

    with col_rec:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.55rem 0;font-size:1.15rem;'>Recommended Resources</h3>", unsafe_allow_html=True)
            recs = recommender.recommend(student, top_n=4, include_completed=False)
            if not recs:
                recs = recommender.recommend(student, top_n=4, include_completed=True)
            for rec in recs:
                r_c1, r_c2 = st.columns([3.1, 1.0], vertical_alignment="center")
                with r_c1:
                    st.markdown(
                        f"<div style='padding:0.2rem 0;'>"
                        f"<span class='luma-badge'>{html.escape(rec['type'])}</span> "
                        f"<span style='color:#B6C3DF;font-size:0.78rem;margin-left:6px;'>{html.escape(rec['subject'])} • {rec['duration_minutes']} min</span>"
                        f"<div style='font-weight:600;color:#F4F7FF;margin-top:3px;font-size:0.93rem;'>{html.escape(rec['title'])}</div>"
                        f"<div style='color:#B6C3DF;font-size:0.81rem;'>{html.escape(rec['reason'])}</div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with r_c2:
                    if st.button("Open", key=f"ov_rec_{rec['resource_id']}", width="stretch"):
                        _open_resource_in_hub(rec["topic_key"], rec["resource_id"])


# ==============================================================================
# 2. AI TUTOR
# ==============================================================================

def render_ai_tutor(
    student: dict[str, Any],
    curriculum: dict[str, Any],
    questions: list[dict[str, Any]],
    tutor_engine: OfflineTutorEngine,
) -> None:
    head_l, head_r = st.columns([3.4, 1.0], vertical_alignment="center")
    with head_l:
        render_section_header(
            "AI Tutor",
            "Ask questions in Python, Data Science, Mathematics, or Web Development.",
            badge="OFFLINE TUTOR",
        )
    with head_r:
        if st.button("Clear Chat", width="stretch", key="tutor_clear_btn"):
            clear_student_tutor_history(student["student_id"])
            st.rerun()

    sample_prompts = [
        "What are Python functions?",
        "Explain machine learning.",
        "What is overfitting?",
        "Explain derivatives.",
        "What is the difference between list and tuple?",
        "What is the mean?",
    ]

    st.markdown("<div style='color:#B6C3DF;font-size:0.85rem;margin-bottom:0.45rem;'>Quick questions:</div>", unsafe_allow_html=True)
    queued_prompt = st.session_state.pop("tutor_prefill_query", None)

    with st.container(key="tutor_chips_wrap"):
        for row_start in range(0, len(sample_prompts), 3):
            row_prompts = sample_prompts[row_start : row_start + 3]
            chip_cols = st.columns(3)
            for offset, prompt in enumerate(row_prompts):
                idx = row_start + offset
                with chip_cols[offset]:
                    if st.button(prompt, key=f"tutor_chip_{idx}", width="stretch"):
                        queued_prompt = prompt

    if queued_prompt:
        ask_and_save(student["student_id"], queued_prompt, engine=tutor_engine)
        st.rerun()

    debug_mode = bool(student.get("settings", {}).get("developer_debug", False))
    history = student.get("tutor_history", [])
    if not history:
        render_empty_state(
            "Start a Conversation with LUMA",
            "Say hello or click a quick question above. Your conversation history stays saved to your profile.",
        )
    else:
        with st.container(key="tutor_history_stream"):
            for turn_idx, turn in enumerate(history):
                with st.chat_message("user"):
                    st.markdown(turn.get("query", ""))

                resp = turn.get("response", {})
                with st.chat_message("assistant"):
                    if resp.get("is_conversational"):
                        st.markdown(resp.get("explanation", ""))
                        subjects_list = resp.get("subjects_list") or list(SUBJECT_TOPICS.keys())
                        st.markdown(
                            " ".join(f"<span class='luma-badge luma-badge-info'>{html.escape(s)}</span>" for s in subjects_list),
                            unsafe_allow_html=True,
                        )
                        suggestions = resp.get("action_suggestions", [])
                        if suggestions:
                            s_cols = st.columns(len(suggestions))
                            for s_idx, sug in enumerate(suggestions):
                                with s_cols[s_idx]:
                                    if st.button(sug["label"], key=f"tut_conv_{turn_idx}_{s_idx}", width="stretch"):
                                        if sug.get("type") == "quiz":
                                            _launch_targeted_quiz(
                                                student=student,
                                                questions=questions,
                                                subject=sug.get("subject", "All"),
                                                topic=sug.get("topic", "Weakest Priority"),
                                                difficulty="Adaptive",
                                                count=4,
                                            )
                                        else:
                                            st.session_state["tutor_prefill_query"] = sug["value"]
                                            st.rerun()
                    elif resp.get("supported"):
                        debug_span = (
                            f"<span style='color:#B6C3DF;font-size:0.8rem;margin-left:8px;'>Similarity: {resp.get('confidence', 0):.2f}</span>"
                            if debug_mode
                            else ""
                        )
                        st.markdown(
                            f"<span class='luma-badge'>{html.escape(resp.get('subject', ''))}</span> "
                            f"<span class='luma-badge luma-badge-info' style='margin-left:6px;'>{html.escape(resp.get('topic', ''))}</span>"
                            f"{debug_span}",
                            unsafe_allow_html=True,
                        )
                        if resp.get("clarification"):
                            st.info(resp["clarification"])

                        st.markdown(f"### {resp.get('title', '')}")
                        st.markdown("**Clear Explanation**")
                        st.markdown(resp.get("explanation", ""))

                        st.markdown("**Practical Example**")
                        st.markdown(resp.get("example", ""))

                        st.markdown("**Practice Exercise**")
                        st.info(resp.get("exercise", ""))

                        st.markdown("**Personalized Learning Tip**")
                        st.success(resp.get("learning_tip", ""))

                        resources = resp.get("resources", [])
                        if resources:
                            st.markdown("**Relevant Resources**")
                            rcols = st.columns(len(resources))
                            for r_idx, res in enumerate(resources):
                                with rcols[r_idx]:
                                    match_html = (
                                        f"<div style='color:#B6C3DF;font-size:0.76rem;'>Match: {res.get('relevance_score', 0):.2f}</div>"
                                        if debug_mode
                                        else ""
                                    )
                                    st.markdown(
                                        f"<div class='luma-card' style='padding:0.75rem;margin-bottom:0.4rem;'>"
                                        f"<span class='luma-badge'>{html.escape(res['type'])}</span>"
                                        f"<div style='font-weight:600;font-size:0.86rem;margin-top:4px;'>{html.escape(res['title'])}</div>"
                                        f"{match_html}"
                                        f"</div>",
                                        unsafe_allow_html=True,
                                    )
                                    if st.button("Open Resource", key=f"tut_res_{turn_idx}_{r_idx}_{res['resource_id']}", width="stretch"):
                                        _open_resource_in_hub(res["topic_key"], res["resource_id"])

                        if resp.get("can_start_practice"):
                            if st.button(
                                f"▶ Start Practice: {resp.get('topic')}",
                                type="primary",
                                key=f"tut_practice_{turn_idx}",
                            ):
                                _launch_targeted_quiz(
                                    student=student,
                                    questions=questions,
                                    subject=resp.get("subject", "All"),
                                    topic=resp.get("topic", "All"),
                                    difficulty="Adaptive",
                                    count=4,
                                )
                    else:
                        st.markdown(
                            resp.get(
                                "explanation",
                                "I currently specialize in **Python**, **Data Science**, **Mathematics**, and **Web Development**. Could you ask a question related to one of these subjects?",
                            )
                        )
                        if debug_mode:
                            st.caption(f"[Debug] Top raw similarity: {resp.get('confidence', 0):.2f}")

                        sug_qs = resp.get("suggested_questions") or [
                            f"Explain {c['topic']} in {c['subject']}" for c in resp.get("suggestions", [])[:3]
                        ]
                        if not sug_qs:
                            sug_qs = [
                                "What are Python functions?",
                                "Explain machine learning.",
                                "Explain derivatives.",
                                "What is a database?",
                            ]
                        st.markdown("<div style='color:#B6C3DF;font-size:0.84rem;margin:0.35rem 0;'>Try asking:</div>", unsafe_allow_html=True)
                        sq_cols = st.columns(min(2, len(sug_qs)))
                        for sq_idx, sq in enumerate(sug_qs[:4]):
                            with sq_cols[sq_idx % len(sq_cols)]:
                                if st.button(sq, key=f"tut_unsup_{turn_idx}_{sq_idx}", width="stretch"):
                                    st.session_state["tutor_prefill_query"] = sq
                                    st.rerun()

    user_input = st.chat_input("Ask LUMA a question or say hi...", key="tutor_chat_input")
    if user_input:
        ask_and_save(student["student_id"], user_input, engine=tutor_engine)
        st.rerun()


# ==============================================================================
# 3. INTELLIGENT QUIZ SYSTEM
# ==============================================================================

def render_quizzes(student: dict[str, Any], questions: list[dict[str, Any]]) -> None:
    render_section_header(
        "Intelligent Adaptive Quizzes",
        "84 unique MCQs across 21 topics with shuffled options, adaptive difficulty, and duplicate submission protection.",
        badge="ADAPTIVE ENGINE",
    )

    # Configuration Panel
    with st.expander("Configure & Launch a New Quiz", expanded=("active_quiz" not in st.session_state or st.session_state.get("active_quiz") is None)):
        c1, c2, c3, c4 = st.columns([1.2, 1.4, 1.2, 0.9])
        with c1:
            subject = st.selectbox("Subject", ["All"] + list(SUBJECT_TOPICS.keys()), key="qz_subject")
        with c2:
            if subject == "All":
                topic_opts = ["All", "Weakest Priority"]
            else:
                topic_opts = ["All", "Weakest Priority"] + SUBJECT_TOPICS[subject]
            topic = st.selectbox("Topic", topic_opts, key="qz_topic")
        with c3:
            pref = student.get("settings", {}).get("preferred_difficulty", "Adaptive")
            diff_options = ["Adaptive", "Easy", "Medium", "Hard", "Mixed"]
            default_idx = diff_options.index(pref) if pref in diff_options else 0
            diff_mode = st.selectbox("Difficulty Mode", diff_options, index=default_idx, key="qz_diff")
        with c4:
            # Strict pool count for manual Easy/Medium/Hard; full pool for Adaptive/Mixed
            max_avail = len([
                q for q in questions
                if (subject == "All" or q["subject"] == subject)
                and (topic in ("All", "Weakest Priority") or q["topic"] == topic)
                and (diff_mode not in DIFFICULTIES or q["difficulty"] == diff_mode)
            ])
            max_q = max(1, min(15, max_avail))
            if st.session_state.get("qz_count", 1) > max_q:
                st.session_state["qz_count"] = max_q
            default_q = min(5, max_q)
            q_count = st.number_input("Questions", min_value=1, max_value=max_q, value=default_q, step=1, key="qz_count")

        adaptive_preview = determine_adaptive_difficulty(student, subject=subject)
        if diff_mode == "Adaptive":
            st.info(f"**Adaptive Recommendation -> {adaptive_preview['difficulty']}**: {adaptive_preview['reason']}")
        else:
            st.caption(f"Strict manual mode active: **{diff_mode}** ({max_avail} matching question(s) available; adaptive suggests {adaptive_preview['difficulty']}).")

        if max_avail == 0:
            st.info("No questions match that exact difficulty filter. Choose another difficulty or Mixed.")
        if st.button("Generate Quiz", type="primary", key="qz_generate_btn", disabled=(max_avail == 0)):
            quiz = generate_quiz(
                student=student,
                subject=subject,
                topic=topic,
                difficulty_mode=diff_mode,
                count=int(q_count),
                questions=questions,
            )
            st.session_state["active_quiz"] = quiz
            st.session_state["quiz_answers"] = {}
            st.session_state["quiz_q_idx"] = 0
            st.session_state["quiz_started_at"] = time.time()
            st.session_state["last_quiz_result"] = None
            st.rerun()

    # Active Quiz Runner
    active_quiz = st.session_state.get("active_quiz")
    last_result = st.session_state.get("last_quiz_result")

    if active_quiz and not active_quiz.get("submitted"):
        q_list = active_quiz.get("questions", [])
        if not q_list:
            st.warning("No questions matched those filters. Try expanding Subject or Topic to All.")
        else:
            total = len(q_list)
            q_idx = max(0, min(total - 1, int(st.session_state.get("quiz_q_idx", 0))))
            answers: dict[str, int | None] = st.session_state.setdefault("quiz_answers", {})

            with st.container(border=True):
                st.markdown(
                    f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
                    f"<div><span class='luma-badge'>{html.escape(active_quiz['subject'])}</span> "
                    f"<span class='luma-badge luma-badge-info' style='margin-left:6px;'>Target: {html.escape(active_quiz['target_difficulty'])}</span></div>"
                    f"<div style='color:#B6C3DF;font-size:0.86rem;'>Answered: {sum(1 for q in q_list if answers.get(q['id']) is not None)} / {total}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if len({q["difficulty"] for q in q_list}) > 1:
                    st.caption("Adaptive selection included adjacent difficulty levels to meet your question count.")

                st.markdown(render_progress_bar(f"Question {q_idx + 1} of {total}", 100.0 * (q_idx + 1) / total), unsafe_allow_html=True)

                # Numbered question navigation pills
                nav_cols = st.columns(min(total, 12))
                for i in range(total):
                    with nav_cols[i % len(nav_cols)]:
                        is_cur = i == q_idx
                        is_ans = answers.get(q_list[i]["id"]) is not None
                        label = f"{'● ' if is_ans else ''}{i + 1}"
                        if st.button(
                            label,
                            key=f"qz_nav_{i}",
                            type="primary" if is_cur else "secondary",
                            width="stretch",
                        ):
                            st.session_state["quiz_q_idx"] = i
                            st.rerun()

                cur_q = q_list[q_idx]
                st.markdown(
                    f"<div style='margin:0.8rem 0 0.4rem 0;'>"
                    f"<span style='color:#FFB653;font-size:0.82rem;font-weight:600;'>{html.escape(cur_q['subject'])} :: {html.escape(cur_q['topic'])} • {html.escape(cur_q['difficulty'])}</span>"
                    f"<h3 style='margin:0.35rem 0 0.7rem 0;color:#F4F7FF;'>{html.escape(cur_q['question'])}</h3>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

                radio_key = f"qz_radio_{active_quiz['attempt_id']}_{cur_q['id']}"
                existing_choice = answers.get(cur_q["id"])
                if existing_choice is not None and radio_key not in st.session_state:
                    st.session_state[radio_key] = existing_choice

                chosen_option = st.radio(
                    "Select your answer:",
                    options=list(range(len(cur_q["options"]))),
                    format_func=lambda idx: cur_q["options"][idx],
                    index=existing_choice if existing_choice is not None else None,
                    key=radio_key,
                )
                if chosen_option is not None:
                    answers[cur_q["id"]] = int(chosen_option)

                unanswered = sum(1 for q in q_list if answers.get(q["id"]) is None)
                if unanswered > 0:
                    st.caption(f"Answer all {unanswered} remaining question(s) to enable Submit Quiz.")

                prev_col, next_col, sub_col = st.columns([1, 1, 1.3])
                with prev_col:
                    if st.button("← Previous", disabled=(q_idx == 0), width="stretch", key="qz_prev"):
                        st.session_state["quiz_q_idx"] = max(0, q_idx - 1)
                        st.rerun()
                with next_col:
                    if st.button("Next →", disabled=(q_idx >= total - 1), width="stretch", key="qz_next"):
                        st.session_state["quiz_q_idx"] = min(total - 1, q_idx + 1)
                        st.rerun()
                with sub_col:
                    if st.button(
                        "Submit Quiz",
                        type="primary",
                        width="stretch",
                        key="qz_submit",
                        disabled=(unanswered > 0),
                    ):
                        elapsed = int(time.time() - st.session_state.get("quiz_started_at", time.time()))
                        try:
                            res = submit_quiz(
                                student_id=student["student_id"],
                                quiz_session=active_quiz,
                                selected_answers=answers,
                                duration_seconds=elapsed,
                            )
                            st.session_state["last_quiz_result"] = res
                            st.rerun()
                        except (DuplicateSubmissionError, ValueError) as err:
                            st.warning(str(err))

    # Evaluation Result Screen
    if last_result:
        with st.container(border=True):
            score = last_result["score_pct"]
            tier_badge = "luma-badge-success" if score >= 80 else ("luma-badge" if score >= 60 else "luma-badge-warn")
            st.markdown(
                f"<span class='luma-badge {tier_badge}'>QUIZ COMPLETED</span>"
                f"<h2 style='margin:0.4rem 0;'>Score: {last_result['correct_count']} / {last_result['total_questions']} ({score:.1f}%)</h2>"
                f"<p style='color:#B6C3DF;margin:0;'>Subject: {html.escape(last_result['subject'])} | Difficulty: {html.escape(last_result['difficulty'])} | Time: {last_result['duration_seconds']}s</p>",
                unsafe_allow_html=True,
            )
            r_b1, r_b2 = st.columns(2)
            with r_b1:
                if st.button("↻ Retry Quiz (Same Setup)", type="primary", width="stretch", key="qz_retry_btn"):
                    prev_q = st.session_state.get("active_quiz") or {}
                    _launch_targeted_quiz(
                        student=student,
                        questions=questions,
                        subject=prev_q.get("subject", "All"),
                        topic=prev_q.get("topic", "All"),
                        difficulty=prev_q.get("difficulty_mode", "Adaptive"),
                        count=prev_q.get("requested_count", 5),
                    )
            with r_b2:
                if st.button("View Updated Analytics →", width="stretch", key="qz_to_analytics"):
                    _navigate_to("Analytics")

        st.markdown("### Answer Review & Explanations")
        for idx, qr in enumerate(last_result.get("question_results", []), start=1):
            status_txt = "✅ Correct" if qr["is_correct"] else "❌ Incorrect"
            chosen_txt = qr["options"][qr["selected_index"]] if qr["selected_index"] is not None else "Not answered"
            correct_txt = qr["options"][qr["correct_index"]]
            with st.expander(f"Q{idx}. {qr['question']} — {status_txt}", expanded=not qr["is_correct"]):
                st.markdown(f"**Topic:** {qr['subject']} :: {qr['topic']} ({qr['difficulty']})")
                st.markdown(f"**Your Answer:** {chosen_txt}")
                st.markdown(f"**Correct Answer:** {correct_txt}")
                st.info(f"**Explanation:** {qr['explanation']}")

    # Quiz History
    st.markdown("### Quiz History")
    history = list(reversed(student.get("quiz_history", [])))
    if not history:
        render_empty_state("No Quiz Attempts Yet", "Generate and submit your first quiz above to start tracking adaptive mastery.")
    else:
        for att in history[:12]:
            score_val = float(att.get("score_pct", 0.0))
            b_cls = "luma-badge-success" if score_val >= 80 else ("luma-badge" if score_val >= 60 else "luma-badge-warn")
            st.markdown(
                f"""
                <div class="luma-card" style="padding:0.9rem 1.15rem;margin-bottom:0.65rem;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                    <div>
                      <strong style="color:#F4F7FF;">{html.escape(att.get('subject', ''))} :: {html.escape(att.get('topic', ''))}</strong>
                      <div style="color:#B6C3DF;font-size:0.82rem;">{html.escape(str(att.get('timestamp', ''))[:16])} • {html.escape(att.get('difficulty', ''))} • {att.get('correct_count')}/{att.get('total_questions')} correct</div>
                    </div>
                    <span class="luma-badge {b_cls}">{score_val:.1f}%</span>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# ==============================================================================
# 4. PERSONALIZED STUDY PLAN
# ==============================================================================

def render_study_plan(
    student: dict[str, Any],
    curriculum: dict[str, Any],
    questions: list[dict[str, Any]],
) -> None:
    render_section_header(
        "Personalized 7-Day Study Plan",
        "Dynamically scheduled around your weakest quiz topics, incomplete lessons, and daily study goal.",
        badge="PERSISTENT SCHEDULE",
    )

    plan = ensure_study_plan(student["student_id"])
    prog = compute_study_plan_progress(plan)

    if is_study_plan_expired(plan):
        st.warning("This 7-day study plan covers an earlier week. Click **Regenerate Plan** to schedule a new week starting today.")

    top_l, top_r = st.columns([3, 1.1], vertical_alignment="center")
    with top_l:
        st.markdown(
            render_progress_bar(
                "Weekly Schedule Completion",
                prog["completion_pct"],
                f"({prog['completed_tasks']}/{prog['total_tasks']} tasks • {prog['completed_days']}/7 full days)",
            ),
            unsafe_allow_html=True,
        )
    with top_r:
        if st.button("↻ Regenerate Plan", width="stretch", key="sp_regen_btn"):
            ensure_study_plan(student["student_id"], force_regenerate=True)
            st.rerun()

    for day in plan.get("days", []):
        with st.container(border=True):
            d_tasks = day.get("tasks", [])
            done_cnt = sum(1 for t in d_tasks if t.get("completed"))
            day_pct = 100.0 * done_cnt / len(d_tasks) if d_tasks else 0.0
            live_lbl = day_label(day["date"]).upper()

            h_left, h_right = st.columns([3, 1.3], vertical_alignment="center")
            with h_left:
                st.markdown(
                    f"<span class='luma-badge'>DAY {day['day_number']} • {html.escape(live_lbl)}</span> "
                    f"<span class='luma-badge luma-badge-info' style='margin-left:6px;'>{html.escape(day['priority'])}</span>"
                    f"<h3 style='margin:0.45rem 0 0.15rem 0;'>{html.escape(day['subject'])} — {html.escape(day['topic'])}</h3>"
                    f"<p style='color:#B6C3DF;font-size:0.84rem;margin:0;'>{html.escape(day['date'])} • Planned Duration: {day['duration_minutes']} min ({done_cnt}/{len(d_tasks)} tasks)</p>",
                    unsafe_allow_html=True,
                )
            with h_right:
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Lesson", key=f"sp_les_{day['day_number']}", width="stretch"):
                        _open_resource_in_hub(day["topic_key"], None)
                with b2:
                    if st.button("Quiz", key=f"sp_qz_{day['day_number']}", type="primary", width="stretch"):
                        _launch_targeted_quiz(student, questions, day["subject"], day["topic"], count=4)

            st.markdown(render_progress_bar("Day Progress", day_pct), unsafe_allow_html=True)

            for task in d_tasks:
                val = st.checkbox(
                    f"**{task['kind']}** ({task['duration_minutes']} min): {task['title']}",
                    value=bool(task.get("completed", False)),
                    key=f"sp_chk_{day['day_number']}_{task['task_id']}",
                )
                if val != bool(task.get("completed", False)):
                    set_study_task_status(student["student_id"], day["day_number"], task["task_id"], val)
                    st.rerun()


# ==============================================================================
# 5. RESOURCES & MULTI-SUBJECT LEARNING
# ==============================================================================

def render_resources(
    student: dict[str, Any],
    curriculum: dict[str, Any],
    questions: list[dict[str, Any]],
    recommender: ContentRecommender,
) -> None:
    render_section_header(
        "Multi-Subject Learning & Resource Hub",
        "Explore interactive lessons, worked examples, practice exercises, and TF-IDF personalized recommendations.",
        badge="21 TOPICS • 105 RESOURCES",
    )

    completed_topics = set(student.get("completed_topics", []))
    completed_res = set(student.get("completed_resources", []))

    # Direct opened-resource spotlight when navigated via an "Open Resource" button
    focus_res_id = st.session_state.get("resource_focus_id")
    if focus_res_id:
        focused_res = next((r for r in curriculum.get("resources", []) if r.get("resource_id") == focus_res_id), None)
        if focused_res:
            r_done = focused_res["resource_id"] in completed_res
            with st.container(border=True):
                top_r_l, top_r_r = st.columns([3.4, 0.8], vertical_alignment="center")
                with top_r_l:
                    st.markdown(
                        f"<span class='luma-badge'>OPENED RESOURCE • {html.escape(focused_res['type'].upper())}</span> "
                        f"<span class='luma-badge luma-badge-info' style='margin-left:6px;'>{html.escape(focused_res['subject'])} :: {html.escape(focused_res['topic'])}</span>"
                        f"<h3 style='margin:0.4rem 0 0.2rem 0;'>{html.escape(focused_res['title'])}</h3>",
                        unsafe_allow_html=True,
                    )
                with top_r_r:
                    if st.button("Close", key="res_close_spotlight", width="stretch"):
                        st.session_state["resource_focus_id"] = None
                        st.rerun()
                st.caption(f"Difficulty: {focused_res['difficulty']} • Est. {focused_res['duration_minutes']} min | {focused_res['summary']}")
                st.markdown(focused_res["content"])
                if st.button(
                    "✓ Resource Completed" if r_done else "Mark Resource Complete",
                    type="primary" if not r_done else "secondary",
                    key=f"res_spot_done_{focused_res['resource_id']}",
                ):
                    mark_resource_completed(student["student_id"], focused_res["resource_id"], completed=not r_done)
                    st.rerun()

    tab_lessons, tab_recs = st.tabs(["Interactive Curriculum Lessons", "TF-IDF Resource Recommender & Library"])

    with tab_lessons:
        focus_key = st.session_state.get("resource_focus_topic_key") or student.get("active_topic_key") or get_all_topic_keys()[0]
        default_subj, default_topic = split_topic_key(focus_key)
        subj_list = list(SUBJECT_TOPICS.keys())
        subj_idx = subj_list.index(default_subj) if default_subj in subj_list else 0

        sel_c1, sel_c2 = st.columns(2)
        with sel_c1:
            sel_subj = st.selectbox("Select Subject", subj_list, index=subj_idx, key="res_les_subj")
        with sel_c2:
            top_list = SUBJECT_TOPICS[sel_subj]
            if st.session_state.get("res_les_topic") not in top_list:
                st.session_state["res_les_topic"] = top_list[0]
            top_idx = top_list.index(default_topic) if default_topic in top_list else 0
            sel_topic = st.selectbox("Select Topic", top_list, index=top_idx, key="res_les_topic")

        active_key = f"{sel_subj}::{sel_topic}"
        st.session_state["resource_focus_topic_key"] = active_key
        topic_data = get_topic_by_key(active_key, curriculum)

        if topic_data:
            is_done = active_key in completed_topics
            with st.container(border=True):
                l_head, l_act = st.columns([2.6, 1.4], vertical_alignment="center")
                with l_head:
                    status_badge = "<span class='luma-badge luma-badge-success'>COMPLETED</span>" if is_done else "<span class='luma-badge'>IN PROGRESS</span>"
                    st.markdown(
                        f"{status_badge} <span style='color:#B6C3DF;font-size:0.84rem;margin-left:8px;'>Est. {topic_data['estimated_minutes']} min</span>"
                        f"<h2 style='margin:0.4rem 0 0.25rem 0;'>{html.escape(sel_subj)} :: {html.escape(sel_topic)}</h2>"
                        f"<p style='color:#B6C3DF;margin:0;'>{html.escape(topic_data['summary'])}</p>",
                        unsafe_allow_html=True,
                    )
                with l_act:
                    toggle_label = "✓ Completed (Click to Undo)" if is_done else "Mark Lesson Completed"
                    if st.button(toggle_label, type="primary" if not is_done else "secondary", width="stretch", key=f"res_toggle_{active_key}"):
                        toggle_topic_completion(student["student_id"], active_key)
                        st.rerun()

                st.markdown("---")
                st.markdown("### Concept Explanation")
                st.markdown(topic_data["explanation"])

                ex = topic_data.get("worked_example", {})
                st.markdown(f"### Worked Example — {ex.get('title', '')}")
                st.code(ex.get("code_or_steps", ""))
                st.markdown(ex.get("walkthrough", ""))

                pe = topic_data.get("practice_exercise", {})
                st.markdown(f"### Practice Exercise — {pe.get('title', '')}")
                st.info(pe.get("prompt", ""))
                if student.get("settings", {}).get("show_hints", True):
                    with st.expander("Need a Hint?"):
                        st.markdown(pe.get("hint", ""))
                with st.expander("View Reference Solution"):
                    st.code(pe.get("solution", ""))

                act_1, act_2 = st.columns(2)
                with act_1:
                    if st.button(f"◎ Quiz This Topic ({sel_topic})", type="primary", width="stretch", key=f"res_quiz_{active_key}"):
                        _launch_targeted_quiz(student, questions, sel_subj, sel_topic, count=4)
                with act_2:
                    if st.button(f"✦ Ask AI Tutor About {sel_topic}", width="stretch", key=f"res_tutor_{active_key}"):
                        st.session_state["tutor_prefill_query"] = f"Explain {sel_topic} in {sel_subj}"
                        _navigate_to("AI Tutor")

            # Companion resources for this topic
            topic_resources = [r for r in curriculum.get("resources", []) if r.get("topic_key") == active_key]
            if topic_resources:
                st.markdown(f"### Study Materials for {sel_topic}")
                for res in topic_resources:
                    r_done = res["resource_id"] in completed_res
                    expanded = focus_res_id == res["resource_id"]
                    with st.expander(f"[{res['type']}] {res['title']} ({res['duration_minutes']}m) {'✓' if r_done else ''}", expanded=expanded):
                        st.caption(f"Difficulty: {res['difficulty']} | {res['summary']}")
                        st.markdown(res["content"])
                        if st.button(
                            "✓ Resource Completed" if r_done else "Mark Resource Complete",
                            key=f"res_done_les_{res['resource_id']}",
                        ):
                            mark_resource_completed(student["student_id"], res["resource_id"], completed=not r_done)
                            st.rerun()

    with tab_recs:
        f1, f2, f3 = st.columns([1.8, 1.1, 1.1])
        with f1:
            search_q = st.text_input("Search by topic or keyword (TF-IDF Cosine Similarity)", placeholder="e.g., overfitting, derivatives, React hooks, SQL index", key="rec_search_q")
        with f2:
            rec_subj = st.selectbox("Subject Filter", ["All"] + list(SUBJECT_TOPICS.keys()), key="rec_subj_filter")
        with f3:
            rec_type = st.selectbox("Resource Type", ["All"] + RESOURCE_TYPES, key="rec_type_filter")

        hide_done = st.checkbox("Hide already completed resources", value=False, key="rec_hide_done")
        results = recommender.recommend(
            student=student,
            top_n=15,
            subject_filter=rec_subj,
            type_filter=rec_type,
            custom_query=search_q,
            include_completed=not hide_done,
        )

        if not results:
            render_empty_state("No Matching Resources", "Try clearing your search query or switching filters to All.")
        else:
            for res in results:
                r_done = res["resource_id"] in completed_res
                expanded = focus_res_id == res["resource_id"]
                with st.expander(
                    f"[{res['type']}] {res['title']} — {res['subject']} :: {res['topic']} (Score {res['recommendation_score']:.2f}) {'✓' if r_done else ''}",
                    expanded=expanded,
                ):
                    st.markdown(
                        f"<span class='luma-badge'>{html.escape(res['type'])}</span> "
                        f"<span class='luma-badge luma-badge-info' style='margin-left:6px;'>{html.escape(res['difficulty'])}</span> "
                        f"<span style='color:#B6C3DF;font-size:0.84rem;margin-left:8px;'>TF-IDF Sim: {res['similarity_score']:.2f} | {html.escape(res['reason'])}</span>",
                        unsafe_allow_html=True,
                    )
                    st.markdown(res["content"])
                    c_btn1, c_btn2 = st.columns([1.2, 1.2])
                    with c_btn1:
                        if st.button(
                            "✓ Completed" if r_done else "Mark Resource Complete",
                            key=f"rec_mark_{res['resource_id']}",
                            width="stretch",
                        ):
                            mark_resource_completed(student["student_id"], res["resource_id"], completed=not r_done)
                            st.rerun()
                    with c_btn2:
                        if st.button(
                            f"Open {res['topic']} Lesson",
                            key=f"rec_open_les_{res['resource_id']}",
                            width="stretch",
                        ):
                            record_activity(student["student_id"], minutes=5, actions=1)
                            _open_resource_in_hub(res["topic_key"], res["resource_id"])
