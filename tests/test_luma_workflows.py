"""Automated pytest suite for Persistence, Mixed Analytics, Study Plan, Corrupted JSON, and Reports."""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.analytics import calculate_learning_streak, compute_student_analytics
from src.data_store import (
    CorruptedStoreError,
    create_student_profile,
    get_active_student_id,
    get_student,
    load_curriculum,
    load_questions,
    load_students_store,
    save_student,
    set_active_student,
    toggle_topic_completion,
)
from src.quiz_engine import determine_adaptive_difficulty
from src.reports import generate_csv_report, generate_txt_report
from src.study_plan import (
    compute_study_plan_progress,
    day_label,
    ensure_study_plan,
    generate_study_plan,
    is_study_plan_expired,
    set_study_task_status,
)


def test_json_persistence_and_profile_isolation(isolated_students_path: Path) -> None:
    fresh = create_student_profile(
        name="Kiran Kumar",
        email="kiran@luma.edu",
        program="B.Tech CSE",
        activate=True,
        students_path=isolated_students_path,
    )
    assert get_active_student_id(isolated_students_path) == fresh["student_id"]

    toggle_topic_completion(fresh["student_id"], "Python::Functions", completed=True, students_path=isolated_students_path)
    kiran_reloaded = get_student(fresh["student_id"], isolated_students_path)
    kiran_reloaded["settings"]["reduced_motion"] = True
    save_student(kiran_reloaded, isolated_students_path)

    set_active_student("stu_sakthi", isolated_students_path)
    sakthi = get_student("stu_sakthi", isolated_students_path)
    assert sakthi["settings"]["reduced_motion"] is False
    assert get_student(fresh["student_id"], isolated_students_path)["settings"]["reduced_motion"] is True


def test_missing_and_corrupted_json_handling(tmp_path: Path) -> None:
    missing_curr = tmp_path / "missing_curriculum.json"
    with pytest.raises(FileNotFoundError):
        load_curriculum(missing_curr)

    missing_q = tmp_path / "missing_questions.json"
    with pytest.raises(FileNotFoundError):
        load_questions(missing_q)

    corrupt_students = tmp_path / "corrupt_students.json"
    corrupt_students.write_text("{invalid json!!", encoding="utf-8")
    with pytest.raises(CorruptedStoreError):
        load_students_store(corrupt_students)
    # Corrupted file must NOT be silently overwritten
    assert corrupt_students.read_text(encoding="utf-8") == "{invalid json!!"


def test_analytics_calculations_and_empty_state(isolated_students_path: Path) -> None:
    sakthi = get_student("stu_sakthi", isolated_students_path)
    an = compute_student_analytics(sakthi, reference_date=date(2026, 12, 26))

    assert an["total_quizzes"] == 6
    assert an["average_score"] == 75.0
    assert an["highest_score"] == 100.0
    assert an["lowest_score"] == 50.0
    assert an["accuracy_pct"] == 75.0
    assert an["learning_streak"] == 6
    assert calculate_learning_streak(sakthi, date(2026, 12, 28)) == 0
    assert an["completed_lessons"] == 6
    assert an["total_lessons"] == 21
    assert "Python" in an["strongest_subjects"]
    assert {w["topic"] for w in an["weakest_topics"]} == {"Calculus", "Machine Learning"}
    assert len(an["weekly_df"]) == 7

    # Brand new student empty state: never flag unattempted topics as weak
    empty_stu = create_student_profile("Empty Learner", students_path=isolated_students_path)
    empty_an = compute_student_analytics(empty_stu)
    assert empty_an["total_quizzes"] == 0
    assert empty_an["average_score"] == 0.0
    assert empty_an["learning_streak"] == 0
    assert empty_an["course_completion_pct"] == 0.0
    assert empty_an["weakest_topics"] == []


def test_mixed_subject_analytics_and_statistics_disambiguation() -> None:
    mixed_attempt = {
        "subject": "Mixed",
        "score_pct": 50.0,
        "correct_count": 1,
        "total_questions": 2,
        "question_results": [
            {"subject": "Mathematics", "topic_key": "Mathematics::Statistics", "is_correct": True},
            {"subject": "Data Science", "topic_key": "Data Science::Statistics", "is_correct": False},
        ],
    }
    student = {"quiz_history": [mixed_attempt]}

    assert compute_student_analytics(student)["total_quizzes"] == 1
    assert compute_student_analytics(student, "Mathematics")["accuracy_pct"] == 100.0
    assert compute_student_analytics(student, "Data Science")["total_questions_answered"] == 1
    assert compute_student_analytics(student, "Data Science")["accuracy_pct"] == 0.0
    assert determine_adaptive_difficulty(student, "Mathematics")["difficulty"] == "Hard"
    assert determine_adaptive_difficulty(student, "Data Science")["difficulty"] == "Easy"
    assert determine_adaptive_difficulty(student, "Python")["difficulty"] == "Easy"


def test_streak_calculation_consecutive_days() -> None:
    today = date(2026, 12, 26)
    stu = {
        "daily_activity": {
            (today - timedelta(days=3)).isoformat(): {"minutes": 20, "actions": 1},
            (today - timedelta(days=1)).isoformat(): {"minutes": 30, "actions": 2},
            today.isoformat(): {"minutes": 25, "actions": 1},
        },
        "quiz_history": [],
    }
    assert calculate_learning_streak(stu, reference_date=today) == 2


def test_study_plan_dates_durations_and_persistence(isolated_students_path: Path) -> None:
    assert day_label("2026-12-28", date(2026, 12, 28)) == "Today"
    assert day_label("2026-12-29", date(2026, 12, 28)) == "Tomorrow"
    assert day_label("2026-12-26", date(2026, 12, 28)) == "Saturday"

    for goal in (20, 45, 75):
        small_plan = generate_study_plan({"settings": {"daily_goal_minutes": goal}})
        for day in small_plan["days"]:
            assert sum(t["duration_minutes"] for t in day["tasks"]) == goal

    old_plan = generate_study_plan({"settings": {"daily_goal_minutes": 45}}, start_date=date(2026, 12, 1))
    assert is_study_plan_expired(old_plan, today=date(2026, 12, 28)) is True

    plan = ensure_study_plan("stu_sakthi", students_path=isolated_students_path)
    assert len(plan["days"]) == 7
    assert is_study_plan_expired(plan) is False

    top_3_topics = {d["topic"] for d in plan["days"][:3]}
    assert "Calculus" in top_3_topics or "Machine Learning" in top_3_topics

    first_day = plan["days"][0]
    first_task = first_day["tasks"][0]
    updated_plan = set_study_task_status(
        "stu_sakthi",
        first_day["day_number"],
        first_task["task_id"],
        True,
        students_path=isolated_students_path,
    )
    prog = compute_study_plan_progress(updated_plan)
    assert prog["completed_tasks"] == 1
    assert prog["completion_pct"] > 0.0

    reloaded = get_student("stu_sakthi", isolated_students_path)
    assert reloaded["study_plan"]["days"][0]["tasks"][0]["completed"] is True


def test_report_exports_txt_and_csv(isolated_students_path: Path) -> None:
    sakthi = get_student("stu_sakthi", isolated_students_path)
    txt = generate_txt_report(sakthi)
    csv_text = generate_csv_report(sakthi)

    assert "Sakthi" in txt
    assert "PERFORMANCE SUMMARY" in txt
    assert "QUIZ HISTORY" in txt
    assert "RECOMMENDED 7-DAY STUDY PLAN" in txt

    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0][0] == "Section"
    sections = {row[0] for row in rows[1:]}
    assert {"Student Info", "Summary", "Quiz History", "Study Plan"} <= sections
