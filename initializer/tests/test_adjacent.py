import io
import sys

import pytest

from init_project import derive, git, main, render
from support import (EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, PJ06_FILES, TEMPLATE_ORIGIN,
                     VERIFY_NAME, VERIFY_SLUG, file_map, tree_digest)

ARGS = ["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO]


def test_adjacent_creates_unborn_main_repository_next_to_checkout(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone", extra=PJ06_FILES)
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert tree_digest(checkout) == before
    assert file_map(dest) == expected
    assert git(dest, "symbolic-ref", "HEAD").strip() == "refs/heads/main"
    assert git(dest, "rev-list", "--all") == ""
    assert git(dest, "remote") == ""


@pytest.mark.parametrize(("setup", "args", "message"), [
    (lambda c: (c.parent / EXAMPLE_SLUG).mkdir(), ARGS, EXAMPLE_SLUG),
    (lambda c: (c.parent / EXAMPLE_SLUG).write_text(""), ARGS, EXAMPLE_SLUG),
    (lambda c: (c.parent / EXAMPLE_SLUG).symlink_to("missing"), ARGS, EXAMPLE_SLUG),
    (None, ["--name", "a<b", "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO], "--name"),
    (None, ["--name", EXAMPLE_NAME, "--owner", "bad owner", "--repo", EXAMPLE_REPO], "--owner"),
    (None, ["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER, "--repo", "a..b"], "--repo"),
    (None, ["--name", EXAMPLE_NAME, "--repo", EXAMPLE_REPO], "--owner"),
    (lambda c: git(c, "remote", "remove", "origin"), ARGS, "origin"),
    (lambda c: git(c, "remote", "set-url", "origin", "not a url"), ARGS, "not a url"),
    (lambda c: git(c, "remote", "set-url", "origin", "https://gitlab.com/trackness/spa-react-python.git"), ARGS, "gitlab.com"),
], ids=["destination-dir", "destination-file", "destination-broken-link", "invalid-name", "invalid-owner",
        "invalid-repo", "missing-owner", "missing-origin", "unparseable-origin", "non-github-origin"])
def test_adjacent_rejections_change_nothing(make_checkout, monkeypatch, capsys, fake_gh, setup, args, message):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    checkout = make_checkout(TEMPLATE_ORIGIN)
    if setup:
        setup(checkout)
    before = tree_digest(checkout.parent)
    assert main(args, root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout.parent) == before  # so no application, and no commit
    assert fake_gh.read_text(encoding="utf-8") == ("" if "--owner" in args else "api user --jq .login\n")  # gh only for a missing owner's login


def test_repeated_adjacent_initialization_is_rejected(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    assert main(ARGS, root=checkout) == 0
    before = tree_digest(checkout.parent)
    assert main(ARGS, root=checkout) == 1
    assert tree_digest(checkout.parent) == before


def test_clone_named_like_the_slug_is_never_offered_for_removal(make_checkout, capsys):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname=EXAMPLE_SLUG)
    before = tree_digest(checkout.parent)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert EXAMPLE_SLUG in err and "Remove" not in err
    assert tree_digest(checkout.parent) == before


def test_task_init_creates_application_with_maximum_length_identifiers(initialized_app):
    assert initialized_app.name == VERIFY_SLUG
    assert len(VERIFY_SLUG) == len(VERIFY_NAME) == 64
    assert (initialized_app / "README.md").read_text(encoding="utf-8").startswith(f"# {VERIFY_NAME}\n")
    assert git(initialized_app, "symbolic-ref", "HEAD").strip() == "refs/heads/main"
