"""Persistent JSON storage layer with validation, file locking, and atomic writes."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

from src.config import (
    CURRICULUM_FILE,
    DATA_DIR,
    QUESTIONS_FILE,
    STUDENTS_FILE,
    get_all_topic_keys,
)

if os.name == "nt":
    import msvcrt
else:
    import fcntl

_THREAD_LOCK = threading.RLock()
_LOCK_STATE = threading.local()


class CorruptedStoreError(ValueError):
    """Raised when a persistent JSON file is unreadable or fails schema validation."""


def _read_json(path: Path) -> dict[str, Any]:
    """Load and parse a UTF-8 JSON file, raising CorruptedStoreError on failure."""
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise CorruptedStoreError(f"Corrupted JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CorruptedStoreError(f"Expected JSON object in {path}, got {type(data).__name__}.")
    return data


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON data to disk using a temporary file and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


@contextmanager
def _locked_store(path: Path) -> Iterator[None]:
    """Serialize read-modify-write cycles safely across threads and local OS processes (re-entrant)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    with _THREAD_LOCK:
        depths = getattr(_LOCK_STATE, "depths", None)
        if depths is None:
            depths = {}
            _LOCK_STATE.depths = depths
        key = str(lock_path.resolve())
        depth = depths.get(key, 0)
        if depth > 0:
            depths[key] = depth + 1
            try:
                yield
            finally:
                depths[key] -= 1
            return

        with lock_path.open("a+b") as lock_fh:
            if os.name == "nt":
                lock_fh.seek(0)
                msvcrt.locking(lock_fh.fileno(), msvcrt.LK_LOCK, 1)
            else:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            depths[key] = 1
            try:
                yield
            finally:
                depths[key] = 0
                if os.name == "nt":
                    lock_fh.seek(0)
                    msvcrt.locking(lock_fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def load_curriculum(curriculum_path: Path | None = None) -> dict[str, Any]:
    """Load and validate curriculum topics, concept FAQs, and resources from JSON."""
    path = curriculum_path or CURRICULUM_FILE
    if not path.exists():
        raise FileNotFoundError(f"Curriculum file missing: {path}")
    data = _read_json(path)
    for key in ("topics", "concepts", "resources"):
        val = data.setdefault(key, [])
        if not isinstance(val, list):
            raise CorruptedStoreError(f"Invalid curriculum '{key}' list in {path}.")
    return data


def load_questions(questions_path: Path | None = None) -> list[dict[str, Any]]:
    """Load and validate all MCQ questions from JSON."""
    path = questions_path or QUESTIONS_FILE
    if not path.exists():
        raise FileNotFoundError(f"Questions file missing: {path}")
    data = _read_json(path)
    questions = data.get("questions", [])
    if not isinstance(questions, list):
        raise CorruptedStoreError(f"Invalid 'questions' list in {path}.")
    return list(questions)


def load_students_store(students_path: Path | None = None) -> dict[str, Any]:
    """Load and validate the students JSON store without overwriting corrupted files."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        if students_path is None and not path.exists():
            demo_path = DATA_DIR / "demo_students.json"
            if demo_path.exists():
                demo = _read_json(demo_path)
                _write_json_atomic(path, demo)
        if not path.exists():
            return {"active_student_id": "", "students": {}}

        data = _read_json(path)
        students = data.get("students")
        if students is None:
            data["students"] = {}
        elif not isinstance(students, dict):
            raise CorruptedStoreError(f"Invalid 'students' object in {path}.")

        if not data.get("active_student_id") and data["students"]:
            data["active_student_id"] = next(iter(data["students"]))
        return data


def save_students_store(store: dict[str, Any], students_path: Path | None = None) -> None:
    """Persist the full students JSON store atomically under a lock."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        _write_json_atomic(path, store)


def list_students(students_path: Path | None = None) -> list[dict[str, Any]]:
    """Return a list of all student profile dictionaries."""
    store = load_students_store(students_path)
    return [_ensure_student_defaults(deepcopy(profile)) for profile in store["students"].values()]


def get_active_student_id(students_path: Path | None = None) -> str:
    """Return the default active student ID stored on disk."""
    store = load_students_store(students_path)
    return str(store.get("active_student_id", ""))


def set_active_student(student_id: str, students_path: Path | None = None) -> dict[str, Any]:
    """Switch the stored default student ID and persist it."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        store = load_students_store(students_path)
        if student_id not in store["students"]:
            raise KeyError(f"Unknown student_id: {student_id}")
        store["active_student_id"] = student_id
        _write_json_atomic(path, store)
        return _ensure_student_defaults(deepcopy(store["students"][student_id]))


def get_student(student_id: str | None = None, students_path: Path | None = None) -> dict[str, Any]:
    """Load a specific student profile (or the default active student if omitted)."""
    store = load_students_store(students_path)
    target_id = student_id or store.get("active_student_id", "")
    if target_id not in store["students"]:
        raise KeyError(f"Student not found: {target_id}")
    profile = deepcopy(store["students"][target_id])
    return _ensure_student_defaults(profile)


def _ensure_student_defaults(profile: dict[str, Any]) -> dict[str, Any]:
    """Populate optional keys on a student profile without overwriting existing data."""
    profile.setdefault("name", "Student")
    profile.setdefault("email", "")
    profile.setdefault("program", "B.Tech Computer Science")
    profile.setdefault("semester", "Semester 1")
    profile.setdefault("bio", "")
    profile.setdefault("avatar_initials", _compute_initials(profile["name"]))
    profile.setdefault("created_at", datetime.now().isoformat(timespec="seconds"))
    profile.setdefault("completed_topics", [])
    profile.setdefault("completed_resources", [])
    all_keys = get_all_topic_keys()
    profile.setdefault("active_topic_key", all_keys[0] if all_keys else "")
    profile.setdefault("daily_activity", {})
    profile.setdefault("quiz_history", [])
    profile.setdefault("tutor_history", [])
    profile.setdefault("study_plan", {"generated_at": "", "days": []})
    settings = profile.setdefault("settings", {})
    settings.setdefault("daily_goal_minutes", 45)
    settings.setdefault("preferred_difficulty", "Adaptive")
    settings.setdefault("reduced_motion", False)
    settings.setdefault("keyboard_shortcuts", True)
    settings.setdefault("show_hints", True)
    settings.setdefault("developer_debug", False)
    return profile


def _compute_initials(name: str) -> str:
    parts = [p for p in name.strip().split() if p]
    if not parts:
        return "LU"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _apply_activity(
    profile: dict[str, Any],
    minutes: int,
    actions: int,
    activity_date: str | None = None,
) -> None:
    day_key = activity_date or date.today().isoformat()
    daily = profile.setdefault("daily_activity", {})
    entry = daily.get(day_key, {"minutes": 0, "actions": 0})
    entry["minutes"] = int(entry.get("minutes", 0)) + max(0, int(minutes))
    entry["actions"] = int(entry.get("actions", 0)) + max(0, int(actions))
    daily[day_key] = entry


def save_student(
    profile: dict[str, Any],
    students_path: Path | None = None,
    add_minutes: int = 0,
    add_actions: int = 0,
    activity_date: str | None = None,
) -> dict[str, Any]:
    """Persist an updated student profile (and optional activity) atomically in one write."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        store = load_students_store(students_path)
        student_id = profile["student_id"]
        normalized = _ensure_student_defaults(deepcopy(profile))
        normalized["avatar_initials"] = _compute_initials(normalized["name"])
        if add_minutes > 0 or add_actions > 0:
            _apply_activity(normalized, add_minutes, add_actions, activity_date)
        store["students"][student_id] = normalized
        _write_json_atomic(path, store)
        return deepcopy(normalized)


def create_student_profile(
    name: str,
    email: str = "",
    program: str = "B.Tech AI & Data Science",
    semester: str = "Semester 1",
    bio: str = "",
    activate: bool = True,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Create a brand-new isolated student profile and persist it."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Student name cannot be empty.")

    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        store = load_students_store(students_path)
        slug = re.sub(r"[^a-z0-9]+", "_", clean_name.lower()).strip("_") or "learner"
        candidate = f"stu_{slug}"
        suffix = 2
        while candidate in store["students"]:
            candidate = f"stu_{slug}_{suffix}"
            suffix += 1

        all_keys = get_all_topic_keys()
        profile = _ensure_student_defaults(
            {
                "student_id": candidate,
                "name": clean_name,
                "email": email.strip() or f"{slug}@luma.edu",
                "program": program.strip() or "B.Tech AI & Data Science",
                "semester": semester.strip() or "Semester 1",
                "bio": bio.strip(),
                "active_topic_key": all_keys[0] if all_keys else "",
            }
        )
        store["students"][candidate] = profile
        if activate or not store.get("active_student_id"):
            store["active_student_id"] = candidate
        _write_json_atomic(path, store)
        return deepcopy(profile)


def record_activity(
    student_id: str,
    minutes: int = 10,
    actions: int = 1,
    activity_date: str | None = None,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Add study minutes and action count to a student's daily activity log."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        profile = get_student(student_id, students_path)
        return save_student(
            profile,
            students_path=students_path,
            add_minutes=minutes,
            add_actions=actions,
            activity_date=activity_date,
        )


def toggle_topic_completion(
    student_id: str,
    topic_key: str,
    completed: bool | None = None,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Mark or unmark a topic as completed for a specific student."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        profile = get_student(student_id, students_path)
        done_set = set(profile.get("completed_topics", []))
        is_currently_done = topic_key in done_set
        target_done = (not is_currently_done) if completed is None else completed

        if target_done:
            done_set.add(topic_key)
            profile["active_topic_key"] = topic_key
        else:
            done_set.discard(topic_key)

        ordered = [k for k in get_all_topic_keys() if k in done_set]
        extras = sorted(done_set - set(ordered))
        profile["completed_topics"] = ordered + extras
        log_mins = 15 if (target_done and not is_currently_done) else 0
        log_acts = 1 if (target_done and not is_currently_done) else 0
        return save_student(profile, students_path=students_path, add_minutes=log_mins, add_actions=log_acts)


def mark_resource_completed(
    student_id: str,
    resource_id: str,
    completed: bool = True,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Record or clear completion of a specific learning resource."""
    path = students_path or STUDENTS_FILE
    with _locked_store(path):
        profile = get_student(student_id, students_path)
        done_list = list(profile.get("completed_resources", []))
        if completed and resource_id not in done_list:
            done_list.append(resource_id)
            profile["completed_resources"] = done_list
            return save_student(profile, students_path=students_path, add_minutes=10, add_actions=1)
        if not completed and resource_id in done_list:
            done_list.remove(resource_id)
            profile["completed_resources"] = done_list
            return save_student(profile, students_path=students_path)
        return profile


def get_topic_by_key(topic_key: str, curriculum: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Retrieve a single topic record by its canonical topic_key."""
    curr = curriculum or load_curriculum()
    for item in curr.get("topics", []):
        if item.get("topic_key") == topic_key:
            return item
    return None
