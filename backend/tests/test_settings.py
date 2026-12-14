import os
from pathlib import Path
from unittest import mock

import pytest
from pydantic import ValidationError

from app.settings import Settings, get_settings


@pytest.fixture
def dotenv_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr("app.settings.ENV_FILE", path)
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    get_settings.cache_clear()
    with mock.patch.dict(os.environ):  # undoes what load_dotenv writes
        yield path
    get_settings.cache_clear()


def test_defaults():
    settings = Settings()
    assert settings.database_path == Path("data/app.db")
    assert (settings.host, settings.port, settings.log_level) == (
        "127.0.0.1",
        8000,
        "INFO",
    )
    assert (settings.shutdown_drain_timeout, settings.shutdown_cleanup_timeout) == (
        10,
        15,
    )
    assert settings.static_dir is None


def test_dotenv_is_read_and_feature_variables_are_ignored(
    dotenv_file, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    dotenv_file.write_text("PORT=9001\nAUTH_ENABLED=true\n", encoding="utf-8")
    assert Settings().port == 8000
    assert get_settings().port == 9001


def test_environment_wins_over_dotenv(dotenv_file, monkeypatch):
    dotenv_file.write_text("PORT=9001\n", encoding="utf-8")
    monkeypatch.setenv("PORT", "9002")
    assert get_settings().port == 9002


@pytest.mark.parametrize("value", ["", "eighty"], ids=["empty", "not-a-number"])
def test_invalid_port_fails_validation(monkeypatch, value):
    monkeypatch.setenv("PORT", value)
    with pytest.raises(ValidationError, match="port"):
        Settings()


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("HOST", ""),
        ("DATABASE_PATH", ""),
        ("STATIC_DIR", ""),
        ("LOG_LEVEL", ""),
        ("LOG_LEVEL", "verbose"),
        ("PORT", "0"),
        ("PORT", "65536"),
        ("SHUTDOWN_DRAIN_TIMEOUT", "-1"),
        ("SHUTDOWN_CLEANUP_TIMEOUT", "-1"),
    ],
)
def test_invalid_setting_fails_validation_naming_it(monkeypatch, variable, value):
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError, match=rf"\n{variable.lower()}\n"):
        Settings()


def test_log_level_is_case_insensitive(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "debug")
    assert Settings().log_level == "debug"
