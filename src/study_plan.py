"""Personalized 7-day study plan generator with dynamic date labels and exact duration budgets."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import get_all_topic_keys, split_topic_key
from src.data_store import get_student, load_curriculum, save_student
from src.recommender import _compute_topic_weakness


def day_label(iso_date: str, today: date | None = None) -> str:
    """Compute a live display label ('Today', 'Tomorrow', or weekday name) for an ISO date."""
    target = date.fromisoformat(iso_date)
    ref = today or date.today()
    gap = (target - ref).days
    return {0: "Today", 1: "Tomorrow"}.get(gap, target.strftime("%A"))


def is_study_plan_expired(plan: dict[str, Any], today: date | None = None) -> bool:
    """Return True if a study plan has no entry for today or its final scheduled date has passed."""
    days = plan.get("days", [])
    if not days:
        return True
    ref_iso = (today or date.today()).isoformat()
    dates = [d.get("date", "") for d in days]
    return ref_iso not in dates


def generate_study_plan(
    student: dict[str, Any],
    curriculum: dict[str, Any] | None = None,
    start_date: date | None = None,
) -> dict[str, Any]:
    """Generate a personalized 7-day schedule prioritizing weak and incomplete topics."""
    curr = curriculum or load_curriculum()
    topics_by_key = {t["topic_key"]: t for t in curr.get("topics", [])}
    weakness_map = _compute_topic_weakness(student)
    completed_topics = set(student.get("completed_topics", []))

    all_keys = get_all_topic_keys()
    ranked_keys = sorted(
        all_keys,
        key=lambda tk: (
            weakness_map.get(tk, 0.5) + (0.25 if tk not in completed_topics else 0.0)
        ),
        reverse=True,
    )

    daily_goal = int(student.get("settings", {}).get("daily_goal_minutes", 45))
    daily_goal = max(20, min(180, daily_goal))
    today = start_date or date.today()

    days: list[dict[str, Any]] = []
    for day_idx in range(7):
        tk = ranked_keys[day_idx % len(ranked_keys)]
        subj, topic = split_topic_key(tk)
        topic_meta = topics_by_key.get(tk, {})

        rev_pool = [k for k in completed_topics if k != tk] or [ranked_keys[(day_idx + 7) % len(ranked_keys)]]
        rev_tk = rev_pool[day_idx % len(rev_pool)]
        rev_subj, rev_topic = split_topic_key(rev_tk)

        plan_date = today + timedelta(days=day_idx)

        # Split daily_goal exactly across the 4 daily tasks (sum == daily_goal)
        lesson_mins = round(daily_goal * 0.40)
        practice_mins = round(daily_goal * 0.25)
        revision_mins = round(daily_goal * 0.15)
        quiz_mins = daily_goal - lesson_mins - practice_mins - revision_mins

        priority_tag = (
            "High Priority (Weak Area)"
            if weakness_map.get(tk, 0.0) >= 0.6
            else ("Incomplete Lesson" if tk not in completed_topics else "Mastery Reinforcement")
        )

        pe_title = topic_meta.get("practice_exercise", {}).get("title", f"{topic} Practice")
        tasks = [
            {
                "task_id": f"day{day_idx + 1}_lesson",
                "kind": "Lesson",
                "title": f"Study {topic} concepts & worked example",
                "duration_minutes": lesson_mins,
                "completed": False,
            },
            {
                "task_id": f"day{day_idx + 1}_practice",
                "kind": "Practice",
                "title": f"Solve exercise: {pe_title}",
                "duration_minutes": practice_mins,
                "completed": False,
            },
            {
                "task_id": f"day{day_idx + 1}_revision",
                "kind": "Revision",
                "title": f"Spaced revision: {rev_topic} ({rev_subj})",
                "duration_minutes": revision_mins,
                "completed": False,
            },
            {
                "task_id": f"day{day_idx + 1}_quiz",
                "kind": "Daily Quiz",
                "title": f"Complete 4-question adaptive quiz on {topic}",
                "duration_minutes": quiz_mins,
                "completed": False,
            },
        ]

        days.append(
            {
                "day_number": day_idx + 1,
                "date": plan_date.isoformat(),
                "day_label": day_label(plan_date.isoformat(), today),
                "subject": subj,
                "topic": topic,
                "topic_key": tk,
                "priority": priority_tag,
                "duration_minutes": daily_goal,
                "tasks": tasks,
            }
        )

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "days": days,
    }


def ensure_study_plan(
    student_id: str,
    students_path: Path | None = None,
    force_regenerate: bool = False,
) -> dict[str, Any]:
    """Return the student's existing 7-day plan, or generate and persist one if absent/forced."""
    student = get_student(student_id, students_path)
    plan = student.get("study_plan", {})
    if force_regenerate or not plan or not plan.get("days"):
        plan = generate_study_plan(student)
        student["study_plan"] = plan
        save_student(student, students_path=students_path)
    return plan


def set_study_task_status(
    student_id: str,
    day_number: int,
    task_id: str,
    completed: bool,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Persist completion state for a specific study plan task in a single atomic write."""
    student = get_student(student_id, students_path)
    plan = student.get("study_plan", {})
    if not plan.get("days"):
        plan = generate_study_plan(student)

    changed_to_done = False
    task_duration = 10
    for day in plan["days"]:
        if int(day.get("day_number", 0)) == int(day_number):
            for task in day.get("tasks", []):
                if task.get("task_id") == task_id:
                    was_done = bool(task.get("completed", False))
                    task["completed"] = bool(completed)
                    task_duration = int(task.get("duration_minutes", 10))
                    changed_to_done = (not was_done) and bool(completed)
                    break

    student["study_plan"] = plan
    save_student(
        student,
        students_path=students_path,
        add_minutes=task_duration if changed_to_done else 0,
        add_actions=1 if changed_to_done else 0,
    )
    return plan


def compute_study_plan_progress(plan: dict[str, Any]) -> dict[str, Any]:
    """Return completion counts and percentage for a 7-day study plan."""
    days = plan.get("days", [])
    total_tasks = 0
    done_tasks = 0
    completed_days = 0
    for day in days:
        tasks = day.get("tasks", [])
        total_tasks += len(tasks)
        day_done = sum(1 for t in tasks if t.get("completed"))
        done_tasks += day_done
        if tasks and day_done == len(tasks):
            completed_days += 1

    pct = round(100.0 * done_tasks / total_tasks, 1) if total_tasks > 0 else 0.0
    return {
        "total_tasks": total_tasks,
        "completed_tasks": done_tasks,
        "completed_days": completed_days,
        "total_days": len(days),
        "completion_pct": pct,
    }
