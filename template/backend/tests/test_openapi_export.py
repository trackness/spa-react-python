import json
import sys

import pytest
from fastapi import FastAPI

from app import openapi


def test_export_writes_the_application_schema(app, tmp_path, monkeypatch):
    # The app fixture's explicit settings, so this test never reaches get_settings().
    monkeypatch.setattr(openapi, "create_app", lambda: app)
    target = tmp_path / "openapi.json"
    openapi.main([str(target)])
    text = target.read_text(encoding="utf-8")
    assert json.loads(text) == app.openapi()
    assert text.startswith('{\n  "openapi": ') and text.endswith("}\n")


def test_export_keeps_non_ascii_characters(tmp_path, monkeypatch):
    monkeypatch.setattr(
        openapi, "create_app", lambda: FastAPI(title="Ærøskøbing Café 漢字")
    )
    target = tmp_path / "openapi.json"
    openapi.main([str(target)])
    assert '"title": "Ærøskøbing Café 漢字"' in target.read_text(encoding="utf-8")


def test_export_reads_the_path_from_the_command_line(app, tmp_path, monkeypatch):
    monkeypatch.setattr(openapi, "create_app", lambda: app)
    target = tmp_path / "openapi.json"
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "openapi.py"), str(target)])
    openapi.main()
    assert json.loads(target.read_text(encoding="utf-8")) == app.openapi()


@pytest.mark.parametrize("count", [0, 2])
def test_export_needs_exactly_one_path(count, tmp_path):
    with pytest.raises(ValueError):
        openapi.main([str(tmp_path / f"{n}.json") for n in range(count)])
