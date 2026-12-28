"""Central configuration, theme palette, navigation items, and curriculum taxonomy."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
NLTK_DATA_DIR = PROJECT_ROOT / "nltk_data"

CURRICULUM_FILE = DATA_DIR / "curriculum.json"
QUESTIONS_FILE = DATA_DIR / "questions.json"
STUDENTS_FILE = DATA_DIR / "students.json"

APP_NAME = "LUMA"
APP_TAGLINE = "AI Smart Educational Assistant"
TASK_ID = "AI-AG-010"

THEME = {
    "background": "#060D20",
    "sidebar": "#08122B",
    "indigo": "#142656",
    "card": "rgba(14, 28, 66, 0.72)",
    "card_solid": "#0E1C42",
    "card_elevated": "#142656",
    "border": "rgba(116, 160, 255, 0.24)",
    "border_solid": "#243E7D",
    "primary": "#FFB653",
    "primary_hover": "#FFC875",
    "primary_glow": "rgba(255, 182, 83, 0.35)",
    "primary_soft": "rgba(255, 182, 83, 0.14)",
    "text": "#F4F7FF",
    "text_secondary": "#B6C3DF",
    "success": "#22C55E",
    "warning": "#FFB653",
    "danger": "#EF4444",
    "info": "#60A5FA",
}

NAV_ITEMS = [
    {"id": "Overview", "label": "Overview", "icon": "◈", "shortcut": "1"},
    {"id": "AI Tutor", "label": "AI Tutor", "icon": "✦", "shortcut": "2"},
    {"id": "Quizzes", "label": "Quizzes", "icon": "◎", "shortcut": "3"},
    {"id": "Study Plan", "label": "Study Plan", "icon": "▤", "shortcut": "4"},
    {"id": "Resources", "label": "Resources", "icon": "◫", "shortcut": "5"},
    {"id": "Analytics", "label": "Analytics", "icon": "◩", "shortcut": "6"},
    {"id": "Teacher View", "label": "Teacher View", "icon": "◉", "shortcut": "7"},
    {"id": "Student Profile", "label": "Student Profile", "icon": "◈", "shortcut": "8"},
    {"id": "Settings", "label": "Settings", "icon": "⚙", "shortcut": "9"},
]

SUBJECT_TOPICS: dict[str, list[str]] = {
    "Python": [
        "Variables and Data Types",
        "Control Flow",
        "Functions",
        "Lists and Dictionaries",
        "File Handling",
        "Object-Oriented Programming",
    ],
    "Data Science": [
        "Data Analysis",
        "Visualization",
        "Statistics",
        "Machine Learning",
        "Deep Learning",
    ],
    "Mathematics": [
        "Algebra",
        "Calculus",
        "Statistics",
        "Linear Algebra",
        "Probability",
    ],
    "Web Development": [
        "HTML and CSS",
        "JavaScript",
        "React",
        "Node.js",
        "Databases",
    ],
}

DIFFICULTIES = ["Easy", "Medium", "Hard"]

RESOURCE_TYPES = [
    "Tutorial",
    "Article",
    "Practice Exercise",
    "Revision Material",
    "Worked Example",
]


def make_topic_key(subject: str, topic: str) -> str:
    """Return a canonical unique key for a (subject, topic) pair."""
    return f"{subject}::{topic}"


def split_topic_key(topic_key: str) -> tuple[str, str]:
    """Split a canonical topic key back into (subject, topic)."""
    if "::" in topic_key:
        subj, top = topic_key.split("::", 1)
        return subj, top
    return "General", topic_key


def get_all_topic_keys() -> list[str]:
    """Return all canonical topic keys in curriculum order."""
    keys: list[str] = []
    for subject, topics in SUBJECT_TOPICS.items():
        for topic in topics:
            keys.append(make_topic_key(subject, topic))
    return keys
