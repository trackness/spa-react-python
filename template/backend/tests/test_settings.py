import os
from pathlib import Path
from unittest import mock

import pytest
from pydantic import ValidationError

from app.settings import Settings, get_settings

DEFAULT_TRUST = "127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"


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
    assert settings.forwarded_allow_ips == DEFAULT_TRUST
    assert settings.static_dir is None


@pytest.mark.parametrize(
    "value", ["", "192.0.2.1", "*"], ids=["empty", "replacement", "wildcard"]
)
def test_forwarded_allow_ips_replaces_the_default(monkeypatch, value):
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", value)
    assert Settings().forwarded_allow_ips == value


def test_dotenv_is_read_and_feature_variables_are_ignored(
    dotenv_file, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    dotenv_file.write_text(
        "PORT=9001\nFORWARDED_ALLOW_IPS=\nAUTH_ENABLED=true\n", encoding="utf-8"
    )
    assert Settings().port == 8000
    settings = get_settings()
    assert (settings.port, settings.forwarded_allow_ips) == (9001, "")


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
