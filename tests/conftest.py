"""Shared pytest fixtures providing isolated temporary JSON student stores."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src import data_store


@pytest.fixture(autouse=True)
def isolated_students_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Copy demo_students.json into tmp_path so tests never mutate live student records."""
    target = tmp_path / "students.json"
    seed = data_store.DATA_DIR / "demo_students.json"
    if not seed.exists():
        seed = data_store.STUDENTS_FILE
    shutil.copyfile(seed, target)
    monkeypatch.setattr(data_store, "STUDENTS_FILE", target)
    return target
