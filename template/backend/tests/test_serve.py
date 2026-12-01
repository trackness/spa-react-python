import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app import serve

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def launches(monkeypatch, settings):
    calls: list[list[str]] = []
    monkeypatch.setattr(serve.launcher, "main", calls.append)
    monkeypatch.setattr(serve, "get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.settings.get_settings", lambda: settings
    )  # migrations/env.py takes it when given no connection
    return calls


def test_serve_migrates_to_head_before_starting_the_launcher(launches, tmp_path):
    serve.main(BACKEND / "pyproject.toml")
    assert launches == [[]]
    with closing(sqlite3.connect(tmp_path / "app.db")) as db:
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert {"alembic_version", "owner", "pet"} <= tables


def test_a_failed_migration_exits_1_and_never_starts_the_launcher(
    launches, monkeypatch, capsys
):
    def fail(*_: object) -> None:
        raise RuntimeError("migration failed on purpose")

    monkeypatch.setattr(serve.command, "upgrade", fail)
    with pytest.raises(SystemExit) as exited:
        serve.main(BACKEND / "pyproject.toml")
    assert exited.value.code == 1
    assert launches == []
    lines = capsys.readouterr().out.splitlines()
    (failure,) = [
        json.loads(line) for line in lines if "startup migration failed" in line
    ]
    assert "migration failed on purpose" in failure["exception"]
