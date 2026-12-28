"""Dynamic learning analytics and Plotly visualizations powered by Pandas and NumPy."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import SUBJECT_TOPICS, THEME, get_all_topic_keys, split_topic_key
from src.recommender import _compute_topic_weakness


def calculate_learning_streak(
    student: dict[str, Any],
    reference_date: date | None = None,
) -> int:
    """Compute consecutive days of active learning ending today or yesterday."""
    today = reference_date or date.today()
    active_dates: set[date] = set()

    for day_str, info in student.get("daily_activity", {}).items():
        if int(info.get("minutes", 0)) > 0 or int(info.get("actions", 0)) > 0:
            try:
                active_dates.add(date.fromisoformat(day_str))
            except ValueError:
                continue

    for attempt in student.get("quiz_history", []):
        ts = str(attempt.get("timestamp", ""))[:10]
        if ts:
            try:
                active_dates.add(date.fromisoformat(ts))
            except ValueError:
                continue

    if not active_dates:
        return 0

    cursor = today if today in active_dates else (today - timedelta(days=1))
    if cursor not in active_dates:
        return 0

    streak = 0
    while cursor in active_dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def subject_attempts(history: list[dict[str, Any]], subject: str) -> list[dict[str, Any]]:
    """Scope quiz history to a subject; mixed quizzes contribute only matching questions."""
    if not subject or subject == "All":
        return list(history)

    scoped: list[dict[str, Any]] = []
    for attempt in history:
        if attempt.get("subject") == subject:
            scoped.append(attempt)
        elif attempt.get("subject") in ("All", "Mixed"):
            rows = [
                r
                for r in attempt.get("question_results", [])
                if (r.get("subject") or split_topic_key(r.get("topic_key", ""))[0]) == subject
            ]
            if rows:
                correct = sum(1 for r in rows if bool(r.get("is_correct")))
                scoped.append(
                    dict(
                        attempt,
                        subject=subject,
                        question_results=rows,
                        total_questions=len(rows),
                        correct_count=correct,
                        score_pct=round(100.0 * correct / len(rows), 2),
                    )
                )
    return scoped


def compute_student_analytics(
    student: dict[str, Any],
    subject_filter: str = "All",
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Compute comprehensive metrics and DataFrames dynamically from a student's history."""
    today = reference_date or date.today()
    all_quizzes = list(student.get("quiz_history", []))
    filtered_quizzes = subject_attempts(all_quizzes, subject_filter)

    scores = np.array([float(q.get("score_pct", 0.0)) for q in filtered_quizzes], dtype=float)
    total_q = sum(int(q.get("total_questions", 0)) for q in filtered_quizzes)
    total_correct = sum(int(q.get("correct_count", 0)) for q in filtered_quizzes)

    average_score = round(float(np.mean(scores)), 1) if scores.size > 0 else 0.0
    highest_score = round(float(np.max(scores)), 1) if scores.size > 0 else 0.0
    lowest_score = round(float(np.min(scores)), 1) if scores.size > 0 else 0.0
    accuracy_pct = round((100.0 * total_correct / total_q), 1) if total_q > 0 else 0.0

    all_topic_keys = get_all_topic_keys()
    completed_topics = set(student.get("completed_topics", []))
    if subject_filter and subject_filter != "All":
        scoped_keys = [k for k in all_topic_keys if split_topic_key(k)[0] == subject_filter]
    else:
        scoped_keys = all_topic_keys
    completed_scoped = [k for k in scoped_keys if k in completed_topics]
    course_completion_pct = (
        round(100.0 * len(completed_scoped) / len(scoped_keys), 1) if scoped_keys else 0.0
    )

    streak = calculate_learning_streak(student, reference_date=today)

    # Subject-wise DataFrame
    subj_rows: list[dict[str, Any]] = []
    for subj, topics in SUBJECT_TOPICS.items():
        subj_quizzes = subject_attempts(all_quizzes, subj)
        subj_scores = [float(q.get("score_pct", 0.0)) for q in subj_quizzes]
        s_total_q = sum(int(q.get("total_questions", 0)) for q in subj_quizzes)
        s_corr_q = sum(int(q.get("correct_count", 0)) for q in subj_quizzes)
        s_keys = [f"{subj}::{t}" for t in topics]
        s_done = sum(1 for k in s_keys if k in completed_topics)
        subj_rows.append(
            {
                "Subject": subj,
                "Quizzes": len(subj_quizzes),
                "Average Score": round(float(np.mean(subj_scores)), 1) if subj_scores else 0.0,
                "Best Score": round(float(np.max(subj_scores)), 1) if subj_scores else 0.0,
                "Accuracy %": round(100.0 * s_corr_q / s_total_q, 1) if s_total_q > 0 else 0.0,
                "Completed Topics": s_done,
                "Total Topics": len(topics),
                "Completion %": round(100.0 * s_done / len(topics), 1) if topics else 0.0,
            }
        )
    subject_df = pd.DataFrame(subj_rows)

    attempted_subjects = subject_df[subject_df["Quizzes"] > 0].sort_values(
        by=["Average Score", "Completion %"], ascending=False
    )
    strongest_subjects = attempted_subjects["Subject"].tolist()

    # Topic-level accuracy & weakness DataFrame (using canonical subject::topic keys)
    weakness_map = _compute_topic_weakness(student)
    topic_attempts: dict[str, list[bool]] = {}
    for q in all_quizzes:
        for qr in q.get("question_results", []):
            tk = qr.get("topic_key")
            if tk:
                topic_attempts.setdefault(tk, []).append(bool(qr.get("is_correct")))

    topic_rows: list[dict[str, Any]] = []
    for tk in scoped_keys:
        subj, top = split_topic_key(tk)
        flags = topic_attempts.get(tk, [])
        acc = round(100.0 * sum(flags) / len(flags), 1) if flags else None
        topic_rows.append(
            {
                "topic_key": tk,
                "Subject": subj,
                "Topic": top,
                "Questions Answered": len(flags),
                "Accuracy %": acc if acc is not None else 0.0,
                "Attempted": len(flags) > 0,
                "Completed": tk in completed_topics,
                "Weakness Score": weakness_map.get(tk, 0.5),
            }
        )
    topic_df = pd.DataFrame(topic_rows)

    # Flag only topics with >= 2 answered questions and < 70% accuracy (never unattempted topics)
    weak_candidates = topic_df[
        (topic_df["Questions Answered"] >= 2) & (topic_df["Accuracy %"] < 70.0)
    ].sort_values(by=["Weakness Score", "Accuracy %"], ascending=[False, True])

    weakest_topics = [
        {
            "topic_key": row["topic_key"],
            "subject": row["Subject"],
            "topic": row["Topic"],
            "accuracy_pct": row["Accuracy %"] if row["Attempted"] else None,
            "completed": bool(row["Completed"]),
            "weakness_score": float(row["Weakness Score"]),
        }
        for _, row in weak_candidates.head(5).iterrows()
    ]

    # Improvement trend DataFrame
    trend_rows: list[dict[str, Any]] = []
    ordered_quizzes = sorted(filtered_quizzes, key=lambda q: str(q.get("timestamp", "")))
    for idx, q in enumerate(ordered_quizzes, start=1):
        ts_raw = str(q.get("timestamp", ""))
        date_part = ts_raw[:10] if len(ts_raw) >= 10 else today.isoformat()
        trend_rows.append(
            {
                "Attempt": idx,
                "Date": date_part,
                "Label": f"#{idx} {q.get('subject', '')[:6]}",
                "Subject": q.get("subject", "Mixed"),
                "Topic": q.get("topic", "Mixed"),
                "Difficulty": q.get("difficulty", "Medium"),
                "Score %": float(q.get("score_pct", 0.0)),
            }
        )
    trend_df = pd.DataFrame(trend_rows)
    if not trend_df.empty:
        trend_df["Rolling Avg"] = trend_df["Score %"].rolling(window=3, min_periods=1).mean().round(1)

    # Last 7 days daily activity & quiz performance
    daily_rows: list[dict[str, Any]] = []
    act_map = student.get("daily_activity", {})
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        d_iso = d.isoformat()
        entry = act_map.get(d_iso, {})
        day_quizzes = [
            float(q.get("score_pct", 0.0))
            for q in filtered_quizzes
            if str(q.get("timestamp", ""))[:10] == d_iso
        ]
        daily_rows.append(
            {
                "Date": d_iso,
                "Day": d.strftime("%a %d"),
                "Study Minutes": int(entry.get("minutes", 0)),
                "Actions": int(entry.get("actions", 0)),
                "Quiz Avg %": round(float(np.mean(day_quizzes)), 1) if day_quizzes else None,
                "Quizzes Taken": len(day_quizzes),
            }
        )
    weekly_df = pd.DataFrame(daily_rows)

    return {
        "total_quizzes": len(filtered_quizzes),
        "average_score": average_score,
        "highest_score": highest_score,
        "lowest_score": lowest_score,
        "accuracy_pct": accuracy_pct,
        "total_questions_answered": total_q,
        "total_correct": total_correct,
        "learning_streak": streak,
        "completed_lessons": len(completed_scoped),
        "total_lessons": len(scoped_keys),
        "course_completion_pct": course_completion_pct,
        "strongest_subjects": strongest_subjects,
        "weakest_topics": weakest_topics,
        "subject_df": subject_df,
        "topic_df": topic_df,
        "trend_df": trend_df,
        "weekly_df": weekly_df,
    }


def _apply_luma_plotly_theme(fig: go.Figure, height: int = 365) -> go.Figure:
    """Apply consistent midnight navy and warm gold styling without overlapping titles or legends."""
    fig.update_layout(
        title=None,
        height=height,
        autosize=True,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=THEME["text"], family="Segoe UI, Inter, sans-serif", size=12),
        margin=dict(l=48, r=42, t=18, b=110),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.34,
            xanchor="center",
            x=0.5,
            title_text="",
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=THEME["text_secondary"], size=11),
        ),
        hoverlabel=dict(
            bgcolor=THEME["card_elevated"],
            bordercolor=THEME["primary"],
            font=dict(color=THEME["text"]),
        ),
    )
    fig.update_xaxes(
        automargin=True,
        tickangle=-20,
        title_text=None,
        gridcolor="rgba(130, 168, 255, 0.11)",
        zerolinecolor="rgba(130, 168, 255, 0.16)",
        tickfont=dict(color=THEME["text_secondary"]),
    )
    fig.update_yaxes(
        automargin=True,
        gridcolor="rgba(130, 168, 255, 0.11)",
        zerolinecolor="rgba(130, 168, 255, 0.16)",
        tickfont=dict(color=THEME["text_secondary"]),
    )
    return fig


def build_weekly_performance_chart(weekly_df: pd.DataFrame, height: int = 350) -> go.Figure:
    """Build a dual-layer weekly activity + quiz score Plotly chart with clean bottom legend."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=weekly_df["Day"],
            y=weekly_df["Study Minutes"],
            name="Study Minutes",
            marker_color="rgba(96, 165, 250, 0.34)",
            marker_line_color="#60A5FA",
            marker_line_width=1.2,
            hovertemplate="%{x}<br>Study Time: %{y} min<extra></extra>",
        )
    )
    scored = weekly_df.dropna(subset=["Quiz Avg %"])
    if not scored.empty:
        fig.add_trace(
            go.Scatter(
                x=scored["Day"],
                y=scored["Quiz Avg %"],
                name="Quiz Score %",
                mode="lines+markers",
                yaxis="y2",
                line=dict(color=THEME["primary"], width=3),
                marker=dict(size=9, color="#F4F7FF", line=dict(color=THEME["primary"], width=2)),
                hovertemplate="%{x}<br>Quiz Avg: %{y:.0f}%<extra></extra>",
            )
        )

    _apply_luma_plotly_theme(fig, height=height)
    fig.update_layout(
        yaxis=dict(title="Minutes", side="left", rangemode="tozero"),
        yaxis2=dict(
            title="Score %",
            overlaying="y",
            side="right",
            range=[0, 105],
            tickmode="array",
            tickvals=[0, 20, 40, 60, 80, 100],
            ticktext=["0%", "20%", "40%", "60%", "80%", "100%"],
            showgrid=False,
            automargin=True,
            tickfont=dict(color=THEME["primary"]),
        ),
    )
    return fig


def build_subject_performance_chart(subject_df: pd.DataFrame, height: int = 350) -> go.Figure:
    """Build grouped bar chart comparing average quiz score and topic completion per subject."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=subject_df["Subject"],
            y=subject_df["Average Score"],
            name="Avg Quiz Score %",
            marker_color=THEME["primary"],
            hovertemplate="%{x}<br>Avg Score: %{y:.0f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=subject_df["Subject"],
            y=subject_df["Completion %"],
            name="Topic Completion %",
            marker_color="#60A5FA",
            hovertemplate="%{x}<br>Completion: %{y:.0f}%<extra></extra>",
        )
    )
    _apply_luma_plotly_theme(fig, height=height)
    fig.update_layout(
        barmode="group",
        yaxis=dict(
            range=[0, 105],
            tickmode="array",
            tickvals=[0, 20, 40, 60, 80, 100],
            ticktext=["0%", "20%", "40%", "60%", "80%", "100%"],
            title="Percentage (%)",
        ),
    )
    return fig


def build_improvement_trend_chart(trend_df: pd.DataFrame, height: int = 350) -> go.Figure:
    """Build quiz improvement trajectory chart with rolling trend line."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=trend_df["Label"],
            y=trend_df["Score %"],
            mode="lines+markers",
            name="Quiz Score %",
            line=dict(color=THEME["primary"], width=2.5),
            marker=dict(size=9, color=THEME["primary"]),
            customdata=trend_df[["Subject", "Topic", "Difficulty", "Date"]],
            hovertemplate=(
                "%{x} (%{customdata[3]})<br>"
                "Subject: %{customdata[0]} | %{customdata[1]}<br>"
                "Difficulty: %{customdata[2]}<br>"
                "Score: %{y:.0f}%<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=trend_df["Label"],
            y=trend_df["Rolling Avg"],
            mode="lines",
            name="3-Quiz Rolling Avg",
            line=dict(color="#22C55E", width=2, dash="dash"),
            hovertemplate="Rolling Avg: %{y:.0f}%<extra></extra>",
        )
    )
    _apply_luma_plotly_theme(fig, height=height)
    fig.update_layout(
        yaxis=dict(
            range=[0, 105],
            tickmode="array",
            tickvals=[0, 20, 40, 60, 80, 100],
            ticktext=["0%", "20%", "40%", "60%", "80%", "100%"],
            title="Score (%)",
        ),
    )
    return fig


def build_daily_activity_chart(weekly_df: pd.DataFrame, height: int = 350) -> go.Figure:
    """Build bar chart of daily study minutes and learning actions."""
    fig = px.bar(
        weekly_df,
        x="Day",
        y="Study Minutes",
        text="Actions",
        color_discrete_sequence=[THEME["primary"]],
    )
    fig.update_traces(
        texttemplate="%{text} acts",
        textposition="outside",
        hovertemplate="%{x}<br>Minutes: %{y}<br>Actions: %{text}<extra></extra>",
    )
    _apply_luma_plotly_theme(fig, height=height)
    fig.update_layout(yaxis=dict(title="Minutes", rangemode="tozero"))
    return fig
