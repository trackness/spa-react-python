import io
import sys

import pytest

from init_project import Identifiers, InitError, ask, derive
from support import EXAMPLE_IMAGE, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG


class FakeTerminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_derive_computes_slug_and_image():
    assert derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO) == Identifiers(EXAMPLE_NAME, EXAMPLE_SLUG, EXAMPLE_IMAGE)


def test_derive_accepts_maximum_lengths():
    assert derive("N" * 64, "o", "r" * 64) == Identifiers("N" * 64, "r" * 64, "ghcr.io/o/" + "r" * 64)


@pytest.mark.parametrize("name", ["", " App", "App ", "App\n", "N" * 65, "a<b", "Tom & Jerry", "$HOME", "a:b", "{x}", '"q"', "it's", "a#b", "My SPA Template", "spa-template thing"])
def test_derive_rejects_name(name):
    with pytest.raises(InitError, match="--name"):
        derive(name, EXAMPLE_OWNER, EXAMPLE_REPO)


@pytest.mark.parametrize("owner", ["", "bad owner", "a/b", "-lead", "a..b", "Spa-Template-Org"])
def test_derive_rejects_owner(owner):
    with pytest.raises(InitError, match="--owner"):
        derive(EXAMPLE_NAME, owner, EXAMPLE_REPO)


@pytest.mark.parametrize("repo", ["", "x/y", "_lead", "a..b", "my__app", "r" * 65, "My-SPA-Template", "spa_template", "Spa.Template"])
def test_derive_rejects_repo(repo):
    with pytest.raises(InitError, match="--repo"):
        derive(EXAMPLE_NAME, EXAMPLE_OWNER, repo)


@pytest.mark.parametrize(("owner", "rule", "other"), [("bad owner", "only letters", "start and end"), ("a..b", "start and end", "only letters")])
def test_segment_error_names_only_the_rule_that_failed(owner, rule, other):
    with pytest.raises(InitError) as error:
        derive(EXAMPLE_NAME, owner, EXAMPLE_REPO)
    assert rule in str(error.value) and other not in str(error.value)


def test_ask_returns_given_value_without_prompting(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert ask("given", "name") == "given"


def test_ask_prompts_when_stdin_is_a_terminal(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", FakeTerminal(EXAMPLE_NAME + "\n"))
    assert ask(None, "name") == EXAMPLE_NAME
    assert "name: " in capsys.readouterr().out


@pytest.mark.parametrize("stdin", [io.StringIO(""), FakeTerminal("")], ids=["not-a-terminal", "end-of-input"])
def test_ask_rejects_missing_value(monkeypatch, stdin):
    monkeypatch.setattr(sys, "stdin", stdin)
    with pytest.raises(InitError, match="--name"):
        ask(None, "name")
