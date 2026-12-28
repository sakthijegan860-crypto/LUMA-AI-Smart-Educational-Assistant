"""Adaptive quiz generation, option shuffling, evaluation, and submission validation."""

from __future__ import annotations

import random
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from src.analytics import subject_attempts
from src.data_store import get_student, load_questions, save_student
from src.recommender import _compute_topic_weakness


class DuplicateSubmissionError(ValueError):
    """Raised when a quiz attempt with the same attempt_id is submitted more than once."""


def determine_adaptive_difficulty(
    student: dict[str, Any],
    subject: str = "All",
    lookback: int = 3,
) -> dict[str, Any]:
    """Determine Easy/Medium/Hard difficulty from the latest 3 relevant subject attempts.

    Rules:
    - New student / no history -> Easy
    - Average < 60%            -> Easy
    - 60% <= Average < 80%     -> Medium
    - Average >= 80%           -> Hard
    """
    history = list(student.get("quiz_history", []))
    relevant = subject_attempts(history, subject)

    if not relevant:
        return {
            "difficulty": "Easy",
            "recent_avg": None,
            "sample_size": 0,
            "reason": "No prior quiz history for this subject yet — starting with Easy foundational questions.",
        }

    recent = relevant[-lookback:]
    avg = sum(float(q.get("score_pct", 0.0)) for q in recent) / len(recent)

    if avg < 60.0:
        diff = "Easy"
        reason = f"Latest {len(recent)} attempt(s) average ({avg:.1f}%) is below 60% — adapting to Easy questions."
    elif avg < 80.0:
        diff = "Medium"
        reason = f"Latest {len(recent)} attempt(s) average ({avg:.1f}%) is 60%–79.9% — adapting to Medium questions."
    else:
        diff = "Hard"
        reason = f"Latest {len(recent)} attempt(s) average ({avg:.1f}%) is 80% or above — advancing to Hard questions."

    return {
        "difficulty": diff,
        "recent_avg": round(avg, 2),
        "sample_size": len(recent),
        "reason": reason,
    }


def generate_quiz(
    student: dict[str, Any],
    subject: str = "All",
    topic: str = "All",
    difficulty_mode: str = "Adaptive",
    count: int = 5,
    questions: list[dict[str, Any]] | None = None,
    seed: int | None = None,
    allow_difficulty_backfill: bool = True,
) -> dict[str, Any]:
    """Generate a randomized quiz prioritizing weak topics without mutating the source bank."""
    pool = list(questions) if questions is not None else load_questions()
    if subject and subject != "All":
        pool = [q for q in pool if q.get("subject") == subject]
    if topic and topic not in ("All", "Weakest Priority"):
        pool = [q for q in pool if q.get("topic") == topic]

    adaptive_info = determine_adaptive_difficulty(student, subject=subject)
    if difficulty_mode == "Adaptive":
        target_difficulty = adaptive_info["difficulty"]
    else:
        target_difficulty = difficulty_mode  # Easy, Medium, Hard, or Mixed

    weakness_map = _compute_topic_weakness(student)
    rng = random.Random(seed)

    def _prioritized_pick(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Sort by weak topic priority with randomized jitter so weak topics appear first."""
        scored: list[tuple[float, dict[str, Any]]] = []
        for q in candidates:
            w = weakness_map.get(q.get("topic_key", ""), 0.5)
            priority = (w * 0.70) + (rng.random() * 0.30)
            scored.append((priority, q))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [q for _, q in scored]

    if target_difficulty == "Mixed":
        ordered = _prioritized_pick(pool)
        selected = ordered[:count]
    else:
        exact = [q for q in pool if q.get("difficulty") == target_difficulty]
        ordered_exact = _prioritized_pick(exact)
        selected = ordered_exact[:count]

        # Strict manual difficulty never backfills; only Adaptive mode may backfill adjacent levels
        if difficulty_mode == "Adaptive" and allow_difficulty_backfill and len(selected) < count:
            selected_ids = {q["id"] for q in selected}
            remaining = [q for q in pool if q["id"] not in selected_ids]
            adj_order = {
                "Easy": {"Medium": 0, "Hard": 1},
                "Medium": {"Easy": 0, "Hard": 0},
                "Hard": {"Medium": 0, "Easy": 1},
            }.get(target_difficulty, {})
            remaining_prioritized = sorted(
                remaining,
                key=lambda q: (
                    adj_order.get(q.get("difficulty", ""), 2),
                    -(weakness_map.get(q.get("topic_key", ""), 0.5) * 0.7 + rng.random() * 0.3),
                ),
            )
            selected.extend(remaining_prioritized[: count - len(selected)])

    # Shuffle question order and shuffle copies of options with remapped correct_index
    rng.shuffle(selected)
    shuffled_questions: list[dict[str, Any]] = []
    for question in selected:
        opts = list(question["options"])
        order = list(range(len(opts)))
        rng.shuffle(order)
        shuffled_opts = [opts[i] for i in order]
        new_correct = order.index(int(question["correct_index"]))
        q_copy = dict(question)
        q_copy["options"] = shuffled_opts
        q_copy["correct_index"] = new_correct
        shuffled_questions.append(q_copy)

    return {
        "attempt_id": f"att_{uuid.uuid4().hex[:10]}",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "subject": subject,
        "topic": topic,
        "difficulty_mode": difficulty_mode,
        "target_difficulty": target_difficulty,
        "adaptive_reason": adaptive_info["reason"],
        "requested_count": count,
        "questions": shuffled_questions,
        "submitted": False,
    }


def evaluate_quiz_answers(
    quiz_session: dict[str, Any],
    selected_answers: dict[str, int | None],
    duration_seconds: int = 0,
) -> dict[str, Any]:
    """Grade answers against the quiz session without persisting."""
    questions = quiz_session.get("questions", [])
    total = len(questions)
    correct_count = 0
    question_results: list[dict[str, Any]] = []

    for q in questions:
        qid = q["id"]
        chosen = selected_answers.get(qid)
        correct_idx = int(q["correct_index"])
        is_correct = chosen is not None and int(chosen) == correct_idx
        if is_correct:
            correct_count += 1
        question_results.append(
            {
                "question_id": qid,
                "subject": q["subject"],
                "topic": q["topic"],
                "topic_key": q["topic_key"],
                "difficulty": q["difficulty"],
                "question": q["question"],
                "options": list(q["options"]),
                "selected_index": chosen,
                "correct_index": correct_idx,
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    score_pct = round((100.0 * correct_count / total), 2) if total > 0 else 0.0

    subj_label = quiz_session.get("subject", "All")
    if subj_label == "All" and questions:
        unique_subjs = {q["subject"] for q in questions}
        subj_label = next(iter(unique_subjs)) if len(unique_subjs) == 1 else "Mixed"

    topic_label = quiz_session.get("topic", "All")
    if topic_label in ("All", "Weakest Priority") and questions:
        unique_topics = {q["topic"] for q in questions}
        topic_label = next(iter(unique_topics)) if len(unique_topics) == 1 else "Mixed"

    return {
        "attempt_id": quiz_session["attempt_id"],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "subject": subj_label,
        "topic": topic_label,
        "difficulty": quiz_session.get("target_difficulty", "Mixed"),
        "difficulty_mode": quiz_session.get("difficulty_mode", "Adaptive"),
        "total_questions": total,
        "correct_count": correct_count,
        "score_pct": score_pct,
        "duration_seconds": max(0, int(duration_seconds)),
        "question_results": question_results,
    }


def submit_quiz(
    student_id: str,
    quiz_session: dict[str, Any],
    selected_answers: dict[str, int | None],
    duration_seconds: int = 0,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Validate completeness, evaluate, and persist a quiz attempt in one atomic write."""
    if quiz_session.get("submitted"):
        raise DuplicateSubmissionError("This quiz session has already been submitted.")

    questions = quiz_session.get("questions", [])
    expected_ids = {q["id"] for q in questions}
    if not expected_ids or len(expected_ids) != len(questions) or set(selected_answers) != expected_ids:
        raise ValueError("Answer every question in the quiz before submitting.")
    for q in questions:
        choice = selected_answers[q["id"]]
        if type(choice) is not int or not (0 <= choice < len(q["options"])):
            raise ValueError("Select a valid answer option for every question.")

    student = get_student(student_id, students_path)
    attempt_id = quiz_session.get("attempt_id", "")
    existing_ids = {q.get("attempt_id") for q in student.get("quiz_history", [])}
    if attempt_id in existing_ids:
        raise DuplicateSubmissionError(f"Duplicate submission blocked for attempt '{attempt_id}'.")

    result = evaluate_quiz_answers(quiz_session, selected_answers, duration_seconds=duration_seconds)
    history = list(student.get("quiz_history", []))
    history.append(result)
    student["quiz_history"] = history

    study_mins = max(5, round(max(60, duration_seconds) / 60))
    save_student(student, students_path=students_path, add_minutes=study_mins, add_actions=1)
    quiz_session["submitted"] = True
    return result
