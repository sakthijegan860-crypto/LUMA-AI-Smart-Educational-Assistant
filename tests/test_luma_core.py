"""Automated pytest suite for LUMA NLP Tutor, Quiz Engine, and Recommender."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from src.analytics import (
    build_improvement_trend_chart,
    build_subject_performance_chart,
    build_weekly_performance_chart,
    compute_student_analytics,
)
from src.config import QUESTIONS_FILE, RESOURCE_TYPES, SUBJECT_TOPICS
from src.data_store import (
    create_student_profile,
    get_student,
    load_curriculum,
    load_questions,
)
from src.nlp_tutor import OfflineTutorEngine, ask_and_save, detect_conversational_intent
from src.quiz_engine import (
    DuplicateSubmissionError,
    determine_adaptive_difficulty,
    evaluate_quiz_answers,
    generate_quiz,
    submit_quiz,
)
from src.recommender import ContentRecommender


def test_curriculum_and_question_bank_completeness() -> None:
    curriculum = load_curriculum()
    questions = load_questions(QUESTIONS_FILE)

    assert len(curriculum["topics"]) == sum(len(v) for v in SUBJECT_TOPICS.values())
    resources = curriculum["resources"]
    assert len(resources) >= 105
    assert {r["type"] for r in resources} == set(RESOURCE_TYPES)
    for r in resources:
        assert len(r["content"].strip()) > 60

    assert len(questions) >= 63
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids))
    assert {q["difficulty"] for q in questions} == {"Easy", "Medium", "Hard"}
    for q in questions:
        assert len(q["options"]) == 4
        assert len(set(q["options"])) == 4
        assert 0 <= q["correct_index"] < 4
        assert q["explanation"].strip()


@pytest.mark.parametrize(
    ("query", "expected_subject", "expected_topic"),
    [
        ("What are Python functions?", "Python", "Functions"),
        ("What is a variable?", "Python", "Variables and Data Types"),
        ("Explain machine learning.", "Data Science", "Machine Learning"),
        ("What is overfitting?", "Data Science", "Machine Learning"),
        ("What is the difference between list and tuple?", "Python", "Lists and Dictionaries"),
        ("What is the mean?", "Data Science", "Statistics"),
        ("Explain derivatives.", "Mathematics", "Calculus"),
        ("Why does my Python function return None?", "Python", "Functions"),
        ("What is probability?", "Mathematics", "Probability"),
        ("What is React?", "Web Development", "React"),
        ("Explain HTML and CSS.", "Web Development", "HTML and CSS"),
        ("What is a database?", "Web Development", "Databases"),
    ],
)
def test_nlp_topic_detection_all_twelve_queries(
    query: str,
    expected_subject: str,
    expected_topic: str,
) -> None:
    engine = OfflineTutorEngine()
    student = get_student("stu_sakthi")
    resp = engine.answer_question(query, student=student)

    assert resp["supported"] is True
    assert resp["subject"] == expected_subject
    assert resp["topic"] == expected_topic
    assert resp["explanation"]
    assert resp["example"]
    assert resp["exercise"]
    assert resp["learning_tip"]
    assert len(resp["resources"]) >= 1
    assert resp["can_start_practice"] is True


def test_nlp_handles_unsupported_questions_honestly() -> None:
    engine = OfflineTutorEngine()
    for bad_query in [
        "What is the weather forecast in Tokyo tomorrow?",
        "How do I bake a chocolate souffle?",
        "",
    ]:
        resp = engine.answer_question(bad_query)
        assert resp["supported"] is False
        assert resp["can_start_practice"] is False
        assert resp["resources"] == []
        assert "Confidence score" not in resp["explanation"]
        assert "OUT OF CURRICULUM SCOPE" not in resp["explanation"]
        assert len(resp["suggested_questions"]) >= 1


@pytest.mark.parametrize(
    ("greeting_query", "expected_intent"),
    [
        ("hi", "greeting"),
        ("  Hello!  ", "greeting"),
        ("hey", "greeting"),
        ("Good morning", "greeting"),
        ("good afternoon", "greeting"),
        ("Good Evening!", "greeting"),
        ("how are you?", "greeting"),
        ("Vanakkam", "greeting"),
        ("hai", "greeting"),
        ("hi luma", "greeting"),
        ("hello luma!", "greeting"),
        ("Who are you?", "identity"),
        ("Thank you", "thanks"),
        ("Help", "help"),
        ("Bye", "bye"),
    ],
)
def test_nlp_conversational_intents_and_no_false_positives(
    greeting_query: str,
    expected_intent: str,
    isolated_students_path: Path,
) -> None:
    engine = OfflineTutorEngine()
    student = get_student("stu_sakthi", isolated_students_path)
    before_activity = dict(student.get("daily_activity", {}))

    resp = ask_and_save("stu_sakthi", greeting_query, engine=engine, students_path=isolated_students_path)
    assert resp["is_conversational"] is True
    assert resp["is_academic"] is False
    assert resp["intent"] == expected_intent
    assert resp["supported"] is True

    if expected_intent in {"greeting", "thanks", "bye"}:
        assert "Sakthi" in resp["explanation"]

    # Greetings must not log academic activity minutes, yet still persist chat history
    after_student = get_student("stu_sakthi", isolated_students_path)
    assert after_student.get("daily_activity", {}) == before_activity
    assert len(after_student["tutor_history"]) == 1

    # Words containing "hi" (like "which", "while", "machine") must NOT be misclassified as greetings
    for academic_word_q in [
        "Which chart should I use for machine learning?",
        "While loop in Python",
    ]:
        conv = detect_conversational_intent(academic_word_q)
        assert conv["intent"] is None


def test_nlp_combined_greeting_and_educational_question(isolated_students_path: Path) -> None:
    engine = OfflineTutorEngine()
    resp = ask_and_save(
        "stu_sakthi",
        "Hi, explain Python functions",
        engine=engine,
        students_path=isolated_students_path,
    )
    assert resp["supported"] is True
    assert resp["is_conversational"] is False
    assert resp["is_academic"] is True
    assert resp["subject"] == "Python"
    assert resp["topic"] == "Functions"
    assert resp["explanation"].startswith("Hello Sakthi!")
    assert resp["can_start_practice"] is True


def test_plotly_charts_have_external_title_bottom_legend_and_integer_ticks() -> None:
    sakthi = get_student("stu_sakthi")
    an = compute_student_analytics(sakthi)
    for fig in (
        build_weekly_performance_chart(an["weekly_df"]),
        build_subject_performance_chart(an["subject_df"]),
        build_improvement_trend_chart(an["trend_df"]),
    ):
        assert fig.layout.title.text is None
        assert fig.layout.legend.orientation == "h"
        assert float(fig.layout.legend.y) < 0
        assert fig.layout.margin.b >= 80
        assert fig.layout.paper_bgcolor == "rgba(0,0,0,0)"

    weekly_fig = build_weekly_performance_chart(an["weekly_df"])
    assert list(weekly_fig.layout.yaxis2.tickvals) == [0, 20, 40, 60, 80, 100]
    assert list(weekly_fig.layout.yaxis2.ticktext) == ["0%", "20%", "40%", "60%", "80%", "100%"]


def test_adaptive_difficulty_boundaries_and_three_attempt_lookback() -> None:
    assert determine_adaptive_difficulty({"quiz_history": []})["difficulty"] == "Easy"

    # Exactly below 60 -> Easy
    assert determine_adaptive_difficulty(
        {"quiz_history": [{"subject": "Python", "score_pct": 59.9}]},
        subject="Python",
    )["difficulty"] == "Easy"

    # 60.0 -> Medium
    assert determine_adaptive_difficulty(
        {"quiz_history": [{"subject": "Python", "score_pct": 60.0}]},
        subject="Python",
    )["difficulty"] == "Medium"

    # 79.9 -> Medium
    assert determine_adaptive_difficulty(
        {"quiz_history": [{"subject": "Python", "score_pct": 79.9}]},
        subject="Python",
    )["difficulty"] == "Medium"

    # 80.0 -> Hard
    assert determine_adaptive_difficulty(
        {"quiz_history": [{"subject": "Python", "score_pct": 80.0}]},
        subject="Python",
    )["difficulty"] == "Hard"

    # Latest 3 attempts determine adaptation (older low scores roll off)
    improving = {
        "quiz_history": [
            {"subject": "Python", "score_pct": 20.0},
            {"subject": "Python", "score_pct": 25.0},
            {"subject": "Python", "score_pct": 85.0},
            {"subject": "Python", "score_pct": 90.0},
            {"subject": "Python", "score_pct": 80.0},
        ]
    }
    res = determine_adaptive_difficulty(improving, subject="Python")
    assert res["difficulty"] == "Hard"
    assert res["sample_size"] == 3


def test_manual_difficulty_strict_and_option_shuffling_without_bank_mutation() -> None:
    bank = load_questions()
    original = deepcopy(bank)
    student = get_student("stu_sakthi")

    # Python::Functions has only 1 Easy question; manual Easy must return strictly 1 Easy question
    manual = generate_quiz(student, "Python", "Functions", "Easy", 4, questions=bank)
    assert len(manual["questions"]) == 1
    assert manual["questions"][0]["difficulty"] == "Easy"

    # Shuffle options cleanly and preserve correct answer text mapping
    quiz = generate_quiz(student, count=len(bank), difficulty_mode="Mixed", questions=bank, seed=27)
    lookup = {q["id"]: q for q in original}
    for q in quiz["questions"]:
        old = lookup[q["id"]]
        assert q["options"][q["correct_index"]] == old["options"][old["correct_index"]]
    assert any(q["options"] != lookup[q["id"]]["options"] for q in quiz["questions"])
    assert bank == original


def test_quiz_incomplete_invalid_and_duplicate_submissions(isolated_students_path: Path) -> None:
    questions = load_questions()
    student = get_student("stu_sakthi", isolated_students_path)

    quiz = generate_quiz(
        student=student,
        subject="All",
        topic="Weakest Priority",
        difficulty_mode="Mixed",
        count=4,
        questions=questions,
        seed=42,
    )
    assert len(quiz["questions"]) == 4

    # Incomplete and invalid submissions must raise ValueError and not mutate history
    before_len = len(get_student("stu_sakthi", isolated_students_path)["quiz_history"])
    for bad_answers in [
        {},
        {quiz["questions"][0]["id"]: 0},
        {q["id"]: 99 for q in quiz["questions"]},
        {"unknown_id": 0},
    ]:
        with pytest.raises(ValueError):
            submit_quiz("stu_sakthi", quiz, bad_answers, students_path=isolated_students_path)
    assert len(get_student("stu_sakthi", isolated_students_path)["quiz_history"]) == before_len

    # Valid submission succeeds once, then duplicate is blocked
    perfect_answers = {q["id"]: q["correct_index"] for q in quiz["questions"]}
    preview = evaluate_quiz_answers(quiz, perfect_answers, duration_seconds=75)
    assert preview["score_pct"] == 100.0
    saved = submit_quiz("stu_sakthi", quiz, perfect_answers, duration_seconds=75, students_path=isolated_students_path)
    assert saved["attempt_id"] == quiz["attempt_id"]

    with pytest.raises(DuplicateSubmissionError):
        submit_quiz("stu_sakthi", quiz, perfect_answers, duration_seconds=75, students_path=isolated_students_path)

    replay_copy = dict(quiz, submitted=False)
    with pytest.raises(DuplicateSubmissionError):
        submit_quiz("stu_sakthi", replay_copy, perfect_answers, duration_seconds=75, students_path=isolated_students_path)


def test_content_recommender_personalization() -> None:
    recommender = ContentRecommender()
    student = get_student("stu_sakthi")

    recs = recommender.recommend(student, top_n=8, include_completed=False)
    assert len(recs) == 8
    completed = set(student["completed_resources"])
    assert all(r["resource_id"] not in completed for r in recs)
    top_subjects = {r["subject"] for r in recs[:4]}
    assert "Mathematics" in top_subjects or "Data Science" in top_subjects


def test_tutor_history_persists_per_student_isolation(isolated_students_path: Path) -> None:
    engine = OfflineTutorEngine()
    ask_and_save("stu_sakthi", "What is overfitting?", engine=engine, students_path=isolated_students_path)

    sakthi = get_student("stu_sakthi", isolated_students_path)
    ananya = get_student("stu_ananya", isolated_students_path)

    assert len(sakthi["tutor_history"]) == 1
    assert sakthi["tutor_history"][0]["query"] == "What is overfitting?"
    assert len(ananya["tutor_history"]) == 0

    fresh = create_student_profile("Test Isolation", students_path=isolated_students_path)
    assert fresh["quiz_history"] == []
    assert fresh["tutor_history"] == []
