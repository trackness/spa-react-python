import pytest

from init_project import git, main
from support import APP_ORIGIN, EXAMPLE_REPO, tree_digest


def modify_tracked(c): (c / "Taskfile.yml").write_text("edited\n")
def add_untracked(c): (c / "notes.txt").write_text("draft\n")
def hide_untracked(c): git(c, "config", "status.showUntrackedFiles", "no"); add_untracked(c)


@pytest.mark.parametrize(("setup", "message"), [
    (modify_tracked, "Taskfile.yml"),
    (add_untracked, "notes.txt"),
    (hide_untracked, "notes.txt"),
    (lambda c: git(c, "remote", "remove", "origin"), "origin"),
], ids=["modified-tracked", "untracked", "untracked-hidden-by-config", "missing-origin"])
def test_in_place_rejections_change_nothing(make_checkout, capsys, fake_gh, setup, message):
    checkout = make_checkout(APP_ORIGIN)
    setup(checkout)
    before = tree_digest(checkout)
    assert main([], root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout) == before
    assert "feat: initial application" not in git(checkout, "log", "--format=%s") and fake_gh.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize("args", [["--repo", EXAMPLE_REPO], ["--visibility", "public"]])
def test_in_place_refuses_the_flags_that_apply_only_from_the_template(make_checkout, capsys, fake_gh, args):
    checkout = make_checkout(APP_ORIGIN)
    before = tree_digest(checkout)
    assert main(args, root=checkout) == 1
    err = capsys.readouterr().err
    assert args[0] in err and "template" in err
    assert tree_digest(checkout) == before and fake_gh.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize(("path", "rule"), [
    ("Example-Owner/my-app-", "origin's repository: 'my-app-' must start and end with a letter or digit"),
    ("Example-Owner/my__app", "origin's repository: 'my__app' gives the slug 'my--app', which must be at most 64 characters"),
    ("example..owner/app", "origin's owner: 'example..owner' must start and end with a letter or digit"),
], ids=["separators", "slug", "owner-separators"])  # parse_origin admits only the character set, so that rule cannot fail here
def test_invalid_origin_repository_is_reported_as_an_origin_problem(make_checkout, capsys, path, rule):
    checkout = make_checkout(f"https://github.com/{path}.git")
    before = tree_digest(checkout)
    assert main([], root=checkout) == 1
    err = capsys.readouterr().err
    assert "origin" in err and "git remote set-url" in err and "--repo" not in err
    assert rule in err
    assert tree_digest(checkout) == before

