"""Analytics, Read-Only Teacher View, Student Profile, and Settings pages."""

from __future__ import annotations

import html
import io
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics import (
    _apply_luma_plotly_theme,
    build_daily_activity_chart,
    build_improvement_trend_chart,
    build_subject_performance_chart,
    compute_student_analytics,
)
from src.config import SUBJECT_TOPICS, THEME
from src.data_store import (
    create_student_profile,
    list_students,
    save_student,
)
from src.nlp_tutor import clear_student_tutor_history
from src.reports import generate_csv_report, generate_txt_report
from src.ui.styles import (
    render_empty_state,
    render_kpi_card,
    render_progress_bar,
    render_section_header,
)


PLOTLY_CLEAN_CONFIG = {"displayModeBar": False, "responsive": True}


def _pluralize(count: int, singular: str, plural: str | None = None) -> str:
    form = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {form}"


def _navigate_to(page: str) -> None:
    st.session_state["current_page"] = page
    try:
        st.query_params["page"] = page
    except Exception:
        pass
    st.rerun()


# ==============================================================================
# 6. LEARNING ANALYTICS
# ==============================================================================

def render_analytics(student: dict[str, Any]) -> None:
    render_section_header(
        "Learning Analytics",
        "Interactive performance metrics, subject mastery, improvement trajectory, and weak-area diagnostics powered by Pandas, NumPy & Plotly.",
        badge="LIVE METRICS",
    )

    filter_c1, filter_c2 = st.columns([1.4, 2.6], vertical_alignment="bottom")
    with filter_c1:
        subj_filter = st.selectbox("Filter Analytics by Subject", ["All"] + list(SUBJECT_TOPICS.keys()), key="an_subj_filter")
    with filter_c2:
        st.caption(f"Showing dynamically computed analytics for **{student['name']}** (`{student['student_id']}`).")

    analytics = compute_student_analytics(student, subject_filter=subj_filter)

    # Top KPI row covering all required metrics
    r1 = st.columns(4)
    with r1[0]:
        st.markdown(
            render_kpi_card(
                "Average Score",
                f"{analytics['average_score']}%" if analytics["total_quizzes"] else "—",
                f"Total Attempts: {analytics['total_quizzes']}",
            ),
            unsafe_allow_html=True,
        )
    with r1[1]:
        st.markdown(
            render_kpi_card(
                "Highest / Lowest",
                f"{analytics['highest_score']:.0f}% / {analytics['lowest_score']:.0f}%" if analytics["total_quizzes"] else "—",
                "Quiz score range",
            ),
            unsafe_allow_html=True,
        )
    with r1[2]:
        st.markdown(
            render_kpi_card(
                "Quiz Accuracy",
                f"{analytics['accuracy_pct']}%" if analytics["total_questions_answered"] else "—",
                f"{analytics['total_correct']}/{analytics['total_questions_answered']} questions correct",
            ),
            unsafe_allow_html=True,
        )
    with r1[3]:
        st.markdown(
            render_kpi_card(
                "Streak & Completion",
                f"{analytics['learning_streak']}d • {analytics['course_completion_pct']}%",
                f"{analytics['completed_lessons']}/{analytics['total_lessons']} topics done",
            ),
            unsafe_allow_html=True,
        )

    if analytics["total_quizzes"] == 0:
        render_empty_state(
            f"No Quiz Data Yet ({subj_filter})",
            "Take a quiz in the Quizzes tab to unlock interactive score trends, accuracy breakdowns, and adaptive insights.",
        )
        if st.button("◎ Go to Quizzes", type="primary", key="an_empty_to_quiz"):
            _navigate_to("Quizzes")
    else:
        ch1, ch2 = st.columns(2)
        with ch1:
            with st.container(border=True):
                st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.12rem;'>Score Improvement Trajectory</h3>", unsafe_allow_html=True)
                st.plotly_chart(build_improvement_trend_chart(analytics["trend_df"]), width="stretch", config=PLOTLY_CLEAN_CONFIG, key="an_trend_chart")
        with ch2:
            with st.container(border=True):
                st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.12rem;'>Subject Mastery & Completion</h3>", unsafe_allow_html=True)
                st.plotly_chart(build_subject_performance_chart(analytics["subject_df"]), width="stretch", config=PLOTLY_CLEAN_CONFIG, key="an_subj_chart")

    ch3, ch4 = st.columns([1.15, 1.0])
    with ch3:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.12rem;'>Daily Learning Activity (Last 7 Days)</h3>", unsafe_allow_html=True)
            if analytics["weekly_df"]["Study Minutes"].sum() == 0:
                render_empty_state("No Recent Daily Activity", "Complete a lesson, ask the AI tutor, or take a quiz to log today's minutes.")
            else:
                st.plotly_chart(build_daily_activity_chart(analytics["weekly_df"]), width="stretch", config=PLOTLY_CLEAN_CONFIG, key="an_daily_chart")

    with ch4:
        with st.container(border=True):
            st.markdown("<h3 style='margin-top:0;'>Strongest Subjects & Weakest Topics</h3>", unsafe_allow_html=True)
            strong = analytics["strongest_subjects"]
            st.markdown(
                f"<p style='margin-bottom:0.75rem;'><strong style='color:#22C55E;'>Strongest Subjects:</strong> "
                f"{html.escape(', '.join(strong[:2]) if strong else 'Take quizzes across subjects to rank')}</p>",
                unsafe_allow_html=True,
            )
            st.markdown("<strong style='color:#FFB653;'>Priority Weak Areas (&ge;2 answers, &lt;70%):</strong>", unsafe_allow_html=True)
            if analytics["weakest_topics"]:
                for w in analytics["weakest_topics"]:
                    acc_txt = f"{w['accuracy_pct']}%" if w["accuracy_pct"] is not None else "Not attempted"
                    st.markdown(
                        f"<div style='display:flex;justify-content:space-between;padding:0.4rem 0;border-bottom:1px solid rgba(116, 160, 255, 0.24);'>"
                        f"<span><strong>{html.escape(w['topic'])}</strong> <span style='color:#B6C3DF;font-size:0.82rem;'>({html.escape(w['subject'])})</span></span>"
                        f"<span class='luma-badge'>{acc_txt}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("No weak topics flagged yet (only topics with at least 2 answers under 70% are flagged).")

    # Interactive Subject & Topic Breakdown Tables
    with st.expander("Detailed Subject & Topic Breakdown Tables", expanded=False):
        st.markdown("**Subject Performance**")
        st.dataframe(analytics["subject_df"], width="stretch", hide_index=True)
        st.markdown("**Topic Accuracy & Progress**")
        st.dataframe(
            analytics["topic_df"].drop(columns=["topic_key"]),
            width="stretch",
            hide_index=True,
        )

    if st.button("← Back to Overview", key="an_to_overview"):
        _navigate_to("Overview")


# ==============================================================================
# 7. TEACHER DASHBOARD (READ-ONLY)
# ==============================================================================

def render_teacher_view() -> None:
    render_section_header(
        "Teacher Analytics Dashboard",
        "Read-only cohort overview comparing student progress, subject mastery, weak areas, and downloadable reports.",
        badge="READ-ONLY VIEW",
    )

    st.info("Local demo view (authentication disabled): reviews and exports synthetic cohort profiles in read-only mode without modifying any student records.")

    students = list_students()
    if not students:
        render_empty_state("No Students Found", "Create a student profile in Student Profile to inspect cohort analytics.")
        return

    cohort_rows: list[dict[str, Any]] = []
    subject_compare_rows: list[dict[str, Any]] = []
    weak_topic_counts: dict[str, list[float]] = {}

    per_student_analytics: dict[str, dict[str, Any]] = {}
    for stu in students:
        an = compute_student_analytics(stu)
        per_student_analytics[stu["student_id"]] = an
        cohort_rows.append(
            {
                "Student ID": stu["student_id"],
                "Name": stu["name"],
                "Program": stu.get("program", ""),
                "Quizzes": an["total_quizzes"],
                "Avg Score %": an["average_score"],
                "Accuracy %": an["accuracy_pct"],
                "Streak (d)": an["learning_streak"],
                "Completed": f"{an['completed_lessons']}/{an['total_lessons']}",
                "Completion %": an["course_completion_pct"],
                "Top Weak Area": an["weakest_topics"][0]["topic"] if an["weakest_topics"] else "—",
            }
        )
        for _, srow in an["subject_df"].iterrows():
            subject_compare_rows.append(
                {
                    "Student": stu["name"],
                    "Subject": srow["Subject"],
                    "Average Score %": srow["Average Score"],
                    "Completion %": srow["Completion %"],
                }
            )
        for _, trow in an["topic_df"].iterrows():
            if trow["Attempted"]:
                weak_topic_counts.setdefault(trow["topic_key"], []).append(float(trow["Accuracy %"]))

    cohort_df = pd.DataFrame(cohort_rows)
    subj_comp_df = pd.DataFrame(subject_compare_rows)

    # Cohort KPIs
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(render_kpi_card("Enrolled Students", str(len(students)), "Persistent JSON profiles"), unsafe_allow_html=True)
    with c2:
        active_avgs = cohort_df[cohort_df["Quizzes"] > 0]["Avg Score %"]
        cls_avg = round(float(active_avgs.mean()), 1) if not active_avgs.empty else 0.0
        st.markdown(render_kpi_card("Class Average Score", f"{cls_avg}%", "Across active quiz-takers"), unsafe_allow_html=True)
    with c3:
        cls_comp = round(float(cohort_df["Completion %"].mean()), 1)
        st.markdown(render_kpi_card("Avg Course Completion", f"{cls_comp}%", "Across 21 topics"), unsafe_allow_html=True)
    with c4:
        total_q = int(cohort_df["Quizzes"].sum())
        st.markdown(render_kpi_card("Total Cohort Quizzes", str(total_q), "Evaluated attempts"), unsafe_allow_html=True)

    # Student Comparison & Subject Performance Charts
    ch_l, ch_r = st.columns(2)
    with ch_l:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.12rem;'>Student Comparison (Score vs Completion)</h3>", unsafe_allow_html=True)
            fig_stu = go.Figure()
            fig_stu.add_trace(go.Bar(x=cohort_df["Name"], y=cohort_df["Avg Score %"], name="Avg Score %", marker_color=THEME["primary"]))
            fig_stu.add_trace(go.Bar(x=cohort_df["Name"], y=cohort_df["Completion %"], name="Completion %", marker_color="#60A5FA"))
            _apply_luma_plotly_theme(fig_stu, height=340)
            fig_stu.update_layout(
                barmode="group",
                yaxis=dict(
                    range=[0, 105],
                    tickmode="array",
                    tickvals=[0, 20, 40, 60, 80, 100],
                    ticktext=["0%", "20%", "40%", "60%", "80%", "100%"],
                    title="Percentage (%)",
                ),
            )
            st.plotly_chart(fig_stu, width="stretch", config=PLOTLY_CLEAN_CONFIG, key="tv_stu_comp_chart")

    with ch_r:
        with st.container(border=True):
            st.markdown("<h3 style='margin:0 0 0.25rem 0;font-size:1.12rem;'>Subject Performance by Student</h3>", unsafe_allow_html=True)
            fig_sub = px.bar(
                subj_comp_df,
                x="Subject",
                y="Average Score %",
                color="Student",
                barmode="group",
                color_discrete_sequence=["#FFB653", "#60A5FA", "#22C55E", "#A78BFA", "#F472B6"],
            )
            _apply_luma_plotly_theme(fig_sub, height=340)
            fig_sub.update_layout(
                yaxis=dict(
                    range=[0, 105],
                    tickmode="array",
                    tickvals=[0, 20, 40, 60, 80, 100],
                    ticktext=["0%", "20%", "40%", "60%", "80%", "100%"],
                    title="Average Score (%)",
                ),
            )
            st.plotly_chart(fig_sub, width="stretch", config=PLOTLY_CLEAN_CONFIG, key="tv_subj_comp_chart")

    # Student List Table + Class Weak Areas
    tbl_col, weak_col = st.columns([1.55, 1.0])
    with tbl_col:
        with st.container(border=True):
            st.markdown("<h3 style='margin-top:0;'>Student Roster & Learning Progress</h3>", unsafe_allow_html=True)
            st.dataframe(cohort_df, width="stretch", hide_index=True)

            buf = io.StringIO()
            cohort_df.to_csv(buf, index=False)
            st.download_button(
                "Download Class Summary (CSV)",
                data=buf.getvalue(),
                file_name="luma_class_summary.csv",
                mime="text/csv",
                key="tv_class_csv",
            )

    with weak_col:
        with st.container(border=True):
            st.markdown("<h3 style='margin-top:0;'>Cohort Weak Area Identification</h3>", unsafe_allow_html=True)
            if weak_topic_counts:
                ranked_weak = sorted(
                    ((tk, sum(vals) / len(vals), len(vals)) for tk, vals in weak_topic_counts.items()),
                    key=lambda item: item[1],
                )
                for tk, avg_acc, cnt in ranked_weak[:6]:
                    subj, top = tk.split("::", 1)
                    st.markdown(
                        f"<div style='display:flex;justify-content:space-between;padding:0.42rem 0;border-bottom:1px solid rgba(116, 160, 255, 0.24);'>"
                        f"<span><strong>{html.escape(top)}</strong> <span style='color:#B6C3DF;font-size:0.8rem;'>({html.escape(subj)}, {cnt} stu)</span></span>"
                        f"<span class='luma-badge luma-badge-warn'>{avg_acc:.0f}%</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("No quiz attempts recorded across students yet.")

    # Individual Student Deep Dive & Report Download
    st.markdown("### Individual Student Inspection & Report Download")
    stu_map = {f"{s['name']} ({s['student_id']})": s for s in students}
    selected_label = st.selectbox("Select Student to Inspect", list(stu_map.keys()), key="tv_inspect_sel")
    inspected = stu_map[selected_label]
    insp_an = per_student_analytics[inspected["student_id"]]

    with st.container(border=True):
        ic1, ic2, ic3 = st.columns([1.8, 1.1, 1.1], vertical_alignment="center")
        with ic1:
            st.markdown(
                f"<h3 style='margin:0;'>{html.escape(inspected['name'])}</h3>"
                f"<p style='color:#B6C3DF;margin:0.2rem 0;'>{html.escape(inspected.get('program', ''))} • {html.escape(inspected.get('semester', ''))} • {html.escape(inspected.get('email', ''))}</p>"
                f"<p style='color:#FFB653;margin:0;font-size:0.9rem;'>Avg: {insp_an['average_score']}% | Accuracy: {insp_an['accuracy_pct']}% | Completed: {insp_an['completed_lessons']}/{insp_an['total_lessons']} | Streak: {insp_an['learning_streak']}d</p>",
                unsafe_allow_html=True,
            )
        with ic2:
            st.download_button(
                "Download TXT Report",
                data=generate_txt_report(inspected),
                file_name=f"luma_report_{inspected['student_id']}.txt",
                mime="text/plain",
                width="stretch",
                key="tv_dl_txt",
            )
        with ic3:
            st.download_button(
                "Download CSV Report",
                data=generate_csv_report(inspected),
                file_name=f"luma_report_{inspected['student_id']}.csv",
                mime="text/csv",
                width="stretch",
                key="tv_dl_csv",
            )

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        for _, srow in insp_an["subject_df"].iterrows():
            st.markdown(
                render_progress_bar(
                    srow["Subject"],
                    srow["Completion %"],
                    f"(Quiz Avg: {srow['Average Score']}% • {int(srow['Completed Topics'])}/{int(srow['Total Topics'])} topics)",
                ),
                unsafe_allow_html=True,
            )


# ==============================================================================
# 8. STUDENT PROFILE
# ==============================================================================

def render_student_profile(student: dict[str, Any]) -> None:
    render_section_header(
        "Student Profile & Account Isolation",
        "Switch between student profiles in your session, update details, create isolated learner accounts, and export personal reports.",
        badge=student["student_id"],
    )

    if st.session_state.pop("reset_profile_picker", False):
        st.session_state.pop("prof_switch_select", None)

    all_students = list_students()
    analytics = compute_student_analytics(student)

    sw_l, sw_r, sw_set = st.columns([2.1, 1.1, 1.0], vertical_alignment="bottom")
    with sw_l:
        options = [s["student_id"] for s in all_students]
        labels = {s["student_id"]: f"{s['name']} — {s.get('program', '')} ({s['student_id']})" for s in all_students}
        cur_idx = options.index(student["student_id"]) if student["student_id"] in options else 0
        chosen_id = st.selectbox(
            "Session Active Student Profile (Each profile keeps completely isolated JSON history)",
            options=options,
            index=cur_idx,
            format_func=lambda sid: labels.get(sid, sid),
            key="prof_switch_select",
        )
    with sw_r:
        if st.button("Switch Active Student", type="primary", width="stretch", key="prof_switch_btn"):
            if chosen_id != student["student_id"]:
                st.session_state["learner_id"] = chosen_id
                try:
                    st.query_params["student"] = chosen_id
                except Exception:
                    pass
                st.session_state["active_quiz"] = None
                st.session_state["last_quiz_result"] = None
                st.session_state["resource_focus_topic_key"] = None
                st.session_state["resource_focus_id"] = None
                st.rerun()
    with sw_set:
        if st.button("⚙ Open Settings", width="stretch", key="prof_to_settings"):
            _navigate_to("Settings")

    c_edit, c_new = st.columns(2)
    with c_edit:
        with st.container(border=True):
            st.markdown("<h3 style='margin-top:0;'>Edit Active Profile</h3>", unsafe_allow_html=True)
            with st.form("edit_profile_form"):
                name = st.text_input("Full Name", value=student.get("name", ""))
                email = st.text_input("Email", value=student.get("email", ""))
                program = st.text_input("Program / Major", value=student.get("program", ""))
                semester = st.text_input("Semester", value=student.get("semester", ""))
                bio = st.text_area("Learning Goals / Bio", value=student.get("bio", ""), height=90)
                submitted = st.form_submit_button("Save Profile Changes", type="primary", width="stretch")
                if submitted:
                    if not name.strip():
                        st.error("Name cannot be empty.")
                    else:
                        updated = dict(student)
                        updated["name"] = name.strip()
                        updated["email"] = email.strip()
                        updated["program"] = program.strip()
                        updated["semester"] = semester.strip()
                        updated["bio"] = bio.strip()
                        save_student(updated)
                        st.success("Profile saved permanently to students.json!")
                        st.rerun()

    with c_new:
        with st.container(border=True):
            st.markdown("<h3 style='margin-top:0;'>Create New Student Profile</h3>", unsafe_allow_html=True)
            st.caption("New profiles begin with clean 0-quiz history so you can test fresh onboarding & empty states.")
            with st.form("create_profile_form"):
                new_name = st.text_input("New Student Name", placeholder="e.g., Priya Nair")
                new_email = st.text_input("Email", placeholder="priya@luma.edu")
                new_program = st.text_input("Program", value="B.Tech AI & Data Science")
                new_sem = st.text_input("Semester", value="Semester 1")
                activate_now = st.checkbox("Switch to new profile immediately", value=True)
                create_btn = st.form_submit_button("Create Isolated Profile", width="stretch")
                if create_btn:
                    try:
                        created = create_student_profile(
                            name=new_name,
                            email=new_email,
                            program=new_program,
                            semester=new_sem,
                            activate=False,
                        )
                        if activate_now:
                            st.session_state["learner_id"] = created["student_id"]
                            st.session_state["reset_profile_picker"] = True
                            st.session_state["resource_focus_topic_key"] = None
                            st.session_state["resource_focus_id"] = None
                            try:
                                st.query_params["student"] = created["student_id"]
                            except Exception:
                                pass
                        st.session_state["active_quiz"] = None
                        st.session_state["last_quiz_result"] = None
                        st.success(f"Created profile '{created['name']}' ({created['student_id']})!")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

    # Export Report Card
    with st.container(border=True):
        st.markdown("<h3 style='margin-top:0;'>Export My Learning Report</h3>", unsafe_allow_html=True)
        st.caption(
            f"Includes profile summary, {analytics['total_quizzes']} quiz attempt(s), "
            f"{analytics['completed_lessons']} completed topic(s), weak areas, mentor feedback, and 7-day study plan."
        )
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                "Download Detailed Report (.TXT)",
                data=generate_txt_report(student),
                file_name=f"luma_report_{student['student_id']}.txt",
                mime="text/plain",
                type="primary",
                width="stretch",
                key="prof_dl_txt",
            )
        with dl2:
            st.download_button(
                "Download Structured Report (.CSV)",
                data=generate_csv_report(student),
                file_name=f"luma_report_{student['student_id']}.csv",
                mime="text/csv",
                width="stretch",
                key="prof_dl_csv",
            )


# ==============================================================================
# 9. SETTINGS
# ==============================================================================

def render_settings(student: dict[str, Any]) -> None:
    render_section_header(
        "Accessibility & Learning Settings",
        "Customize study goals, adaptive quiz preferences, keyboard controls, and reduced-motion accessibility.",
        badge="PERSISTENT PREFERENCES",
    )

    cur_settings = dict(student.get("settings", {}))

    with st.container(border=True):
        with st.form("luma_settings_form"):
            daily_goal = st.slider(
                "Daily Study Goal (minutes)",
                min_value=20,
                max_value=120,
                step=5,
                value=int(cur_settings.get("daily_goal_minutes", 45)),
            )
            diff_opts = ["Adaptive", "Easy", "Medium", "Hard", "Mixed"]
            cur_diff = cur_settings.get("preferred_difficulty", "Adaptive")
            pref_diff = st.selectbox(
                "Default Quiz Difficulty Mode",
                options=diff_opts,
                index=diff_opts.index(cur_diff) if cur_diff in diff_opts else 0,
            )
            reduced_motion = st.checkbox(
                "Enable Reduced Motion (disables glowing pulses, floating book animation, and bar transitions)",
                value=bool(cur_settings.get("reduced_motion", False)),
            )
            keyboard_shortcuts = st.checkbox(
                "Enable Keyboard Navigation Shortcuts (Press keys 1–9 to switch sections)",
                value=bool(cur_settings.get("keyboard_shortcuts", True)),
            )
            show_hints = st.checkbox(
                "Show Guided Hints inside Practice Exercises",
                value=bool(cur_settings.get("show_hints", True)),
            )
            developer_debug = st.checkbox(
                "Developer Debug Mode (show internal AI Tutor similarity scores)",
                value=bool(cur_settings.get("developer_debug", False)),
            )

            save_btn = st.form_submit_button("Save Settings", type="primary")
            if save_btn:
                updated = dict(student)
                updated["settings"] = {
                    "daily_goal_minutes": int(daily_goal),
                    "preferred_difficulty": pref_diff,
                    "reduced_motion": bool(reduced_motion),
                    "keyboard_shortcuts": bool(keyboard_shortcuts),
                    "show_hints": bool(show_hints),
                    "developer_debug": bool(developer_debug),
                }
                save_student(updated)
                st.success("Settings saved to students.json!")
                st.rerun()

    with st.container(border=True):
        st.markdown("<h3 style='margin-top:0;'>Session & Chat Maintenance</h3>", unsafe_allow_html=True)
        st.caption("Actions below affect only the currently active student profile.")
        m1, m2 = st.columns(2)
        with m1:
            if st.button("Clear My AI Tutor History", width="stretch", key="set_clear_chat"):
                clear_student_tutor_history(student["student_id"])
                st.success("Cleared AI Tutor chat history for active student.")
                st.rerun()
        with m2:
            if st.button("Reset Active Quiz Session", width="stretch", key="set_reset_quiz"):
                st.session_state["active_quiz"] = None
                st.session_state["last_quiz_result"] = None
                st.success("Cleared in-progress quiz state.")
                st.rerun()
