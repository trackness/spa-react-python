import io
import json

import pytest
from fastapi.testclient import TestClient

from app.logging import configure_logging
from app.main import create_app
from app.settings import Settings


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for name, field in Settings.model_fields.items():
        monkeypatch.delenv(str(field.validation_alias or name).upper(), raising=False)


@pytest.fixture
def settings(tmp_path):
    return Settings(database_path=tmp_path / "app.db")


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def logs(app):
    stream = io.StringIO()
    configure_logging(app.state.settings.log_level, stream)
    return lambda: [json.loads(line) for line in stream.getvalue().splitlines()]


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client
