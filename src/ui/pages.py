"""Unified export of all nine LUMA page renderers."""

from src.ui.pages_insights import (
    render_analytics,
    render_settings,
    render_student_profile,
    render_teacher_view,
)
from src.ui.pages_learn import (
    render_ai_tutor,
    render_overview,
    render_quizzes,
    render_resources,
    render_study_plan,
)

__all__ = [
    "render_overview",
    "render_ai_tutor",
    "render_quizzes",
    "render_study_plan",
    "render_resources",
    "render_analytics",
    "render_teacher_view",
    "render_student_profile",
    "render_settings",
]
