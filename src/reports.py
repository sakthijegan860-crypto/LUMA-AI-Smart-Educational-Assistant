"""Downloadable TXT and CSV student progress report generation."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from src.analytics import compute_student_analytics
from src.config import split_topic_key
from src.study_plan import day_label, generate_study_plan


def _build_feedback(student: dict[str, Any], analytics: dict[str, Any]) -> list[str]:
    """Generate personalized mentor feedback from dynamic analytics."""
    feedback: list[str] = []
    avg = analytics["average_score"]
    total = analytics["total_quizzes"]
    streak = analytics["learning_streak"]
    strong = analytics["strongest_subjects"]
    weak = analytics["weakest_topics"]

    if total == 0:
        feedback.append(
            "You are just getting started! Take a baseline adaptive quiz in Python or Mathematics to unlock personalized difficulty scaling."
        )
    elif avg >= 80:
        feedback.append(
            f"Strong overall mastery ({avg}% average across {total} quizzes). Keep tackling Hard-tier questions to deepen problem-solving speed."
        )
    elif avg >= 60:
        feedback.append(
            f"Solid steady progress ({avg}% average). Focused revision on your lowest-scoring topics will push you above 80%."
        )
    else:
        feedback.append(
            f"Current average is {avg}%. Switch to Easy worked examples and short daily practice drills to solidify core foundations."
        )

    if strong:
        feedback.append(f"Top performing subject(s): {', '.join(strong[:2])}.")
    if weak:
        weak_names = [f"{w['topic']} ({w['subject']})" for w in weak[:3]]
        feedback.append(f"Priority weak areas to review next: {', '.join(weak_names)}.")

    if streak >= 5:
        feedback.append(f"Impressive {streak}-day study streak — consistency is compounding your retention!")
    elif streak > 0:
        feedback.append(f"Active {streak}-day streak. Log one short session tomorrow to keep momentum going.")
    else:
        feedback.append("Start a fresh daily streak today with a 15-minute tutorial or 4-question check.")

    return feedback


def generate_txt_report(student: dict[str, Any]) -> str:
    """Build a complete, readable TXT student progress report."""
    analytics = compute_student_analytics(student)
    plan = student.get("study_plan", {})
    if not plan.get("days"):
        plan = generate_study_plan(student)
    feedback_lines = _build_feedback(student, analytics)
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "=" * 68,
        "LUMA — AI SMART EDUCATIONAL ASSISTANT | STUDENT PROGRESS REPORT",
        "=" * 68,
        f"Generated At       : {generated_at}",
        f"Student Name       : {student.get('name', 'N/A')}",
        f"Student ID         : {student.get('student_id', 'N/A')}",
        f"Email              : {student.get('email', 'N/A')}",
        f"Program / Semester : {student.get('program', 'N/A')} ({student.get('semester', 'N/A')})",
        "",
        "-" * 68,
        "1. PERFORMANCE SUMMARY",
        "-" * 68,
        f"Total Quizzes      : {analytics['total_quizzes']}",
        f"Average Score      : {analytics['average_score']}%",
        f"Highest Score      : {analytics['highest_score']}%",
        f"Lowest Score       : {analytics['lowest_score']}%",
        f"Question Accuracy  : {analytics['accuracy_pct']}% ({analytics['total_correct']}/{analytics['total_questions_answered']})",
        f"Learning Streak    : {analytics['learning_streak']} day(s)",
        f"Course Completion  : {analytics['course_completion_pct']}% ({analytics['completed_lessons']}/{analytics['total_lessons']} lessons)",
        f"Strongest Subjects : {', '.join(analytics['strongest_subjects']) or 'None recorded yet'}",
        "",
        "-" * 68,
        "2. COMPLETED TOPICS",
        "-" * 68,
    ]

    completed = student.get("completed_topics", [])
    if completed:
        for tk in completed:
            subj, top = split_topic_key(tk)
            lines.append(f"  [x] {subj} — {top}")
    else:
        lines.append("  No topics marked completed yet.")

    lines.extend([
        "",
        "-" * 68,
        "3. WEAK AREAS & PRIORITY TOPICS",
        "-" * 68,
    ])
    if analytics["weakest_topics"]:
        for w in analytics["weakest_topics"]:
            acc_str = f"{w['accuracy_pct']}%" if w["accuracy_pct"] is not None else "Not attempted"
            lines.append(f"  - {w['subject']} :: {w['topic']} (Accuracy: {acc_str}, Priority: {w['weakness_score']:.2f})")
    else:
        lines.append("  No flagged weak areas yet (requires >=2 questions answered under 70%).")

    lines.extend([
        "",
        "-" * 68,
        "4. QUIZ HISTORY",
        "-" * 68,
    ])
    quizzes = student.get("quiz_history", [])
    if quizzes:
        for idx, q in enumerate(quizzes, start=1):
            lines.append(
                f"  {idx:02d}. {str(q.get('timestamp', ''))[:16]} | {q.get('subject')} / {q.get('topic')} "
                f"| {q.get('difficulty')} | {q.get('correct_count')}/{q.get('total_questions')} ({q.get('score_pct')}%)"
            )
    else:
        lines.append("  No quiz attempts recorded yet.")

    lines.extend([
        "",
        "-" * 68,
        "5. PERSONALIZED MENTOR FEEDBACK",
        "-" * 68,
    ])
    for fb in feedback_lines:
        lines.append(f"  * {fb}")

    lines.extend([
        "",
        "-" * 68,
        "6. RECOMMENDED 7-DAY STUDY PLAN",
        "-" * 68,
    ])
    for day in plan.get("days", []):
        done_cnt = sum(1 for t in day.get("tasks", []) if t.get("completed"))
        total_cnt = len(day.get("tasks", []))
        lines.append(
            f"  Day {day['day_number']} ({day['date']} - {day_label(day['date'])}): "
            f"{day['subject']} :: {day['topic']} [{day['duration_minutes']} min | {done_cnt}/{total_cnt} tasks done]"
        )
    lines.append("=" * 68)
    return "\n".join(lines)


def generate_csv_report(student: dict[str, Any]) -> str:
    """Build a structured CSV report containing summary metrics, quiz history, weak areas, and study plan."""
    analytics = compute_student_analytics(student)
    plan = student.get("study_plan", {})
    if not plan.get("days"):
        plan = generate_study_plan(student)
    feedback_lines = _build_feedback(student, analytics)

    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["Section", "Field_or_Date", "Subject", "Topic", "Difficulty_or_Status", "Score_or_Value", "Details"])
    writer.writerow(["Student Info", student.get("student_id", ""), "", "", "", student.get("name", ""), f"{student.get('program', '')} ({student.get('semester', '')})"])
    writer.writerow(["Summary", "Average Score %", "", "", "", analytics["average_score"], f"Total Quizzes: {analytics['total_quizzes']}"])
    writer.writerow(["Summary", "Highest / Lowest %", "", "", "", f"{analytics['highest_score']} / {analytics['lowest_score']}", f"Accuracy: {analytics['accuracy_pct']}%"])
    writer.writerow(["Summary", "Learning Streak", "", "", "", analytics["learning_streak"], f"Completion: {analytics['course_completion_pct']}%"])

    for tk in student.get("completed_topics", []):
        subj, top = split_topic_key(tk)
        writer.writerow(["Completed Topic", "", subj, top, "Completed", "100%", ""])

    for w in analytics["weakest_topics"]:
        acc = w["accuracy_pct"] if w["accuracy_pct"] is not None else "Unattempted"
        writer.writerow(["Weak Area", "", w["subject"], w["topic"], "Priority", acc, f"Weakness Score: {w['weakness_score']:.2f}"])

    for q in student.get("quiz_history", []):
        writer.writerow([
            "Quiz History",
            str(q.get("timestamp", ""))[:19],
            q.get("subject", ""),
            q.get("topic", ""),
            q.get("difficulty", ""),
            q.get("score_pct", 0.0),
            f"{q.get('correct_count', 0)}/{q.get('total_questions', 0)} correct",
        ])

    for idx, fb in enumerate(feedback_lines, start=1):
        writer.writerow(["Feedback", f"Note {idx}", "", "", "", "", fb])

    for day in plan.get("days", []):
        done_cnt = sum(1 for t in day.get("tasks", []) if t.get("completed"))
        total_cnt = len(day.get("tasks", []))
        writer.writerow([
            "Study Plan",
            f"Day {day['day_number']} ({day['date']} - {day_label(day['date'])})",
            day["subject"],
            day["topic"],
            day["priority"],
            f"{day['duration_minutes']} min",
            f"{done_cnt}/{total_cnt} tasks completed",
        ])

    return buf.getvalue()
