"""Streamlit AppTest smoke and end-to-end regression suite (including Startup Intro)."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.config import NAV_ITEMS
from src.data_store import get_student
from src.ui import intro as intro_module

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _enter_app(at: AppTest) -> AppTest:
    """Click the startup intro CTA once to enter Overview."""
    at.button(key="intro_start_btn").click().run()
    assert not at.exception
    assert at.session_state["intro_seen"] is True
    assert at.session_state["current_page"] == "Overview"
    return at


def test_intro_first_launch_one_click_entry_and_no_replay() -> None:
    # Fresh session shows only the startup intro
    at = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    assert not at.exception
    assert at.session_state["intro_seen"] is False
    assert any("LUMA" in md.value and "AI Smart Educational Assistant" in md.value for md in at.markdown)
    assert len(at.sidebar.button) == 0
    assert len(at.get("image") or at.get("imgs")) == 1
    assert at.button(key="intro_start_btn").disabled is False

    # One-click entry transitions directly to Overview
    _enter_app(at)
    assert len(at.sidebar.button) == len(NAV_ITEMS)
    assert not any(b.key == "intro_start_btn" for b in at.button)

    # Ordinary reruns, sidebar navigation, tutor chat, and quiz interactions must never replay intro
    at.run()
    assert at.session_state["intro_seen"] is True
    assert not any(b.key == "intro_start_btn" for b in at.button)

    at.sidebar.button(key="nav_AI Tutor").click().run()
    assert at.session_state["current_page"] == "AI Tutor"
    at.button(key="tutor_chip_0").click().run()
    assert at.session_state["intro_seen"] is True
    assert not any(b.key == "intro_start_btn" for b in at.button)

    at.sidebar.button(key="nav_Quizzes").click().run()
    at.button(key="qz_generate_btn").click().run()
    at.radio[0].set_value(0).run()
    assert at.session_state["intro_seen"] is True
    assert not any(b.key == "intro_start_btn" for b in at.button)

    # A separate fresh session shows the intro again
    fresh_session = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    assert not fresh_session.exception
    assert fresh_session.session_state["intro_seen"] is False
    assert fresh_session.button(key="intro_start_btn").disabled is False


def test_intro_missing_image_keeps_button_usable(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(intro_module, "PROJECT_ROOT", tmp_path)
    at = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    assert not at.exception
    assert at.session_state["intro_seen"] is False
    assert len(at.info) >= 1
    start_btn = at.button(key="intro_start_btn")
    assert start_btn.disabled is False

    # Still enters Overview in one click even when book asset is absent
    start_btn.click().run()
    assert not at.exception
    assert at.session_state["intro_seen"] is True
    assert at.session_state["current_page"] == "Overview"


def test_app_renders_all_nine_pages_and_preserves_destination() -> None:
    at = _enter_app(AppTest.from_file(str(APP_PATH), default_timeout=60).run())

    for item in NAV_ITEMS:
        nav_key = f"nav_{item['id']}"
        at.sidebar.button(key=nav_key).click().run()
        assert not at.exception, f"Page '{item['id']}' raised an exception: {at.exception}"
        assert at.session_state["current_page"] == item["id"]
        assert at.session_state["mobile_nav_select"] == item["id"]


def test_dashboard_uses_bundled_png_and_no_raw_svg_anywhere(monkeypatch, tmp_path: Path) -> None:
    # Run from a different working directory to verify PROJECT_ROOT path resolution
    monkeypatch.chdir(tmp_path)
    image_file = APP_PATH.parent / "assets" / "luma-book.png"
    assert image_file.is_file()
    assert image_file.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    at = _enter_app(AppTest.from_file(str(APP_PATH), default_timeout=60).run())
    imgs = at.get("image") or at.get("imgs")
    assert len(imgs) == 1
    assert not any(
        "<svg" in md.value or "<path" in md.value or "softGlow" in md.value or "amberAura" in md.value
        for md in at.markdown
    )


def test_tutor_to_quiz_to_analytics_workflow() -> None:
    at = _enter_app(AppTest.from_file(str(APP_PATH), default_timeout=60).run())
    at.selectbox(key="mobile_nav_select").select("AI Tutor").run()
    assert at.session_state["current_page"] == "AI Tutor"

    at.button(key="tutor_chip_0").click().run()
    assert not at.exception
    assert len(get_student()["tutor_history"]) == 1

    at.button(key="tut_practice_0").click().run()
    assert at.session_state["current_page"] == "Quizzes"
    assert at.button(key="qz_submit").disabled is True

    items = at.session_state["active_quiz"]["questions"]
    assert len(items) == 4
    for idx, q in enumerate(items):
        at.radio[0].set_value(q["correct_index"]).run()
        if idx < len(items) - 1:
            at.button(key="qz_next").click().run()

    assert at.button(key="qz_submit").disabled is False
    at.button(key="qz_submit").click().run()
    assert not at.exception
    assert get_student()["quiz_history"][-1]["score_pct"] == 100.0

    at.button(key="qz_to_analytics").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Analytics"


def test_tutor_greeting_combined_and_unsupported_in_ui() -> None:
    at = _enter_app(AppTest.from_file(str(APP_PATH), default_timeout=60).run())
    at.sidebar.button(key="nav_AI Tutor").click().run()
    assert at.session_state["current_page"] == "AI Tutor"

    at.chat_input[0].set_value("hi").run()
    assert not at.exception
    assert any("Hello Sakthi!" in md.value for md in at.markdown)
    assert not any("OUT OF CURRICULUM SCOPE" in md.value for md in at.markdown)
    assert len(get_student()["tutor_history"]) == 1

    at.chat_input[0].set_value("Hi, explain Python functions").run()
    assert not at.exception
    assert any("Python" in md.value and "Functions" in md.value for md in at.markdown)
    assert len(get_student()["tutor_history"]) == 2

    at.chat_input[0].set_value("How do I bake a chocolate cake?").run()
    assert not at.exception
    assert not any("Confidence score" in md.value for md in at.markdown)
    assert len(get_student()["tutor_history"]) == 3


def test_plural_grammar_helper() -> None:
    from src.ui.pages_learn import _pluralize

    assert _pluralize(0, "Day") == "0 Days"
    assert _pluralize(1, "Day") == "1 Day"
    assert _pluralize(2, "Day") == "2 Days"
    assert _pluralize(1, "Lesson") == "1 Lesson"
    assert _pluralize(1, "Quiz", "Quizzes") == "1 Quiz"
    assert _pluralize(2, "Quiz", "Quizzes") == "2 Quizzes"


def test_overview_open_resource_spotlight() -> None:
    at = _enter_app(AppTest.from_file(str(APP_PATH), default_timeout=60).run())
    rec_buttons = [b for b in at.button if b.key and b.key.startswith("ov_rec_")]
    assert rec_buttons
    target_res_id = rec_buttons[0].key.replace("ov_rec_", "")
    rec_buttons[0].click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Resources"
    assert at.session_state["resource_focus_id"] == target_res_id
    assert any("OPENED RESOURCE" in md.value for md in at.markdown)


def test_browser_refresh_recovers_page_and_student_via_query_params() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=60)
    at.session_state["intro_seen"] = True
    at.query_params["page"] = "Analytics"
    at.query_params["student"] = "stu_ananya"
    at.run()
    assert not at.exception
    assert at.session_state["current_page"] == "Analytics"
    assert at.session_state["learner_id"] == "stu_ananya"
