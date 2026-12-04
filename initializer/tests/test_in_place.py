import io
import sys

import pytest

from init_project import SENTINEL_TEXT, derive, git, main, render
from support import (APP_ORIGINS, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, PJ06_FILES,
                     TEMPLATE_ORIGINS, VERIFY_REPO, VERIFY_SLUG, file_map, tree_digest)

ARGS = ["--name", EXAMPLE_NAME]


def test_in_place_initializes_and_commits(make_checkout):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)  # named spa-react-python: the name is not the identity
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main(ARGS, root=checkout) == 0
    assert file_map(checkout) == expected
    assert not (checkout / "template").exists() and not (checkout / "initializer").exists()
    assert git(checkout, "rev-list", "--count", "HEAD").strip() == "2"
    assert git(checkout, "status", "--porcelain") == ""


@pytest.mark.parametrize("form", ["https", "scp", "ssh"])
def test_both_paths_write_identical_application_files(make_checkout, form):
    template = make_checkout(TEMPLATE_ORIGINS[form], dirname="template-clone", extra=PJ06_FILES)
    application = make_checkout(APP_ORIGINS[form], extra=PJ06_FILES)
    assert main([*ARGS, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO], root=template) == 0
    assert main(ARGS, root=application) == 0
    adjacent = file_map(template.parent / EXAMPLE_SLUG)
    assert adjacent == file_map(application)
    assert {"AGENTS.md", "Taskfile.yml", ".github/workflows/pj06-fixture.yml"} <= adjacent.keys()
    assert not any(p.startswith(("template/", "initializer/")) or p.endswith(".tmpl") or p == "LICENSE" for p in adjacent)
    assert not any(SENTINEL_TEXT.search(data) for data, _ in adjacent.values())


def modify_tracked(c): (c / "Taskfile.yml").write_text("edited\n")
def add_untracked(c): (c / "notes.txt").write_text("draft\n")
def hide_untracked(c): git(c, "config", "status.showUntrackedFiles", "no"); add_untracked(c)


@pytest.mark.parametrize(("setup", "args", "message"), [
    (modify_tracked, ARGS, "Taskfile.yml"),
    (add_untracked, ARGS, "notes.txt"),
    (hide_untracked, ARGS, "notes.txt"),
    (None, [*ARGS, "--owner", "someone-else"], "--owner"),
    (None, [*ARGS, "--repo", "other-repo"], "--repo"),
    (None, [*ARGS, "--github", "public"], "--github: applies only when init creates the repository"),
    (None, ["--name", "a<b"], "--name"),
], ids=["modified-tracked", "untracked", "untracked-hidden-by-config", "owner-differs", "repo-differs", "github-given", "invalid-name"])
def test_in_place_rejections_change_nothing(make_checkout, monkeypatch, capsys, fake_gh, setup, args, message):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    checkout = make_checkout(APP_ORIGINS["https"])
    if setup:
        setup(checkout)
    before = tree_digest(checkout)
    assert main(args, root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout) == before
    assert "feat: initial application" not in git(checkout, "log", "--format=%s") and fake_gh.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize(("path", "rule"), [
    ("Example-Owner/my-app-", "origin's repository: 'my-app-' must start and end with a letter or digit"),
    ("Example-Owner/my__app", "origin's repository: 'my__app' gives the slug 'my--app', which must be at most 64 characters"),
    ("example..owner/app", "origin's owner: 'example..owner' must start and end with a letter or digit"),
], ids=["separators", "slug", "owner-separators"])  # parse_origin admits only the character set, so that rule cannot fail here
def test_invalid_origin_repository_is_reported_as_an_origin_problem(make_checkout, capsys, path, rule):
    checkout = make_checkout(f"https://github.com/{path}.git")
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "origin" in err and "git remote set-url" in err and "--repo" not in err
    assert rule in err
    assert tree_digest(checkout) == before


def test_in_place_keeps_ignored_files(make_checkout):
    checkout = make_checkout(APP_ORIGINS["https"])
    cache = checkout / "initializer/__pycache__/init_project.pyc"
    cache.parent.mkdir()
    cache.write_bytes(b"cached")
    assert main(ARGS, root=checkout) == 0
    assert cache.read_bytes() == b"cached"


def test_tracked_symlink_at_application_path_is_replaced_not_followed(make_checkout, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"precious\n")
    (checkout / "README.md").unlink()
    (checkout / "README.md").symlink_to(outside)
    git(checkout, "commit", "-qam", "chore: link the README outside the checkout")
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main(ARGS, root=checkout) == 0
    assert outside.read_bytes() == b"precious\n"
    assert file_map(checkout) == expected


def test_task_init_initializes_maximum_length_identifiers(initialized_app):
    assert len(VERIFY_REPO) == len(VERIFY_SLUG) == 64
    readme = (initialized_app / "README.md").read_text(encoding="utf-8")
    assert readme.startswith(f"# {VERIFY_REPO}\n") and f"`OTEL_SERVICE_NAME` | `{VERIFY_SLUG}`" in readme
    assert git(initialized_app, "log", "-1", "--format=%s") == "feat: initial application\n"
