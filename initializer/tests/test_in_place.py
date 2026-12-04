import io
import sys

import pytest

import init_project
from init_project import SENTINEL_TEXT, InitError, derive, git, main, render
from support import (APP_ORIGINS, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, PJ06_FILES,
                     TEMPLATE_ORIGINS, file_map, tree_digest)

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
def ignored_at_application_path(c):
    (c / ".git/info/exclude").write_text("THIRD-PARTY-NOTICES\n")
    (c / "THIRD-PARTY-NOTICES").write_text("local\n")
def directory_at_application_path(c):  # template/initializer renders to initializer, which is a tracked directory in the checkout
    (c / "template/initializer").write_text("a file the application needs\n")
    git(c, "add", "template/initializer")
    git(c, "commit", "-qm", "chore: add template/initializer")


@pytest.mark.parametrize(("setup", "args", "message"), [
    (modify_tracked, ARGS, "Taskfile.yml"),
    (add_untracked, ARGS, "notes.txt"),
    (hide_untracked, ARGS, "notes.txt"),
    (ignored_at_application_path, ARGS, "THIRD-PARTY-NOTICES"),
    (directory_at_application_path, ARGS, "initializer: a directory sits where the application needs this file"),
    (None, [*ARGS, "--owner", "someone-else"], "--owner"),
    (None, [*ARGS, "--repo", "other-repo"], "--repo"),
    (None, [*ARGS, "--github", "public"], "--github: applies only when init creates the repository"),
    (None, ["--name", "a<b"], "--name"),
], ids=["modified-tracked", "untracked", "untracked-hidden-by-config", "ignored-at-application-path",
        "directory-at-application-path", "owner-differs", "repo-differs", "github-given", "invalid-name"])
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


def test_repeated_in_place_initialization_is_rejected(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    assert main(ARGS, root=checkout) == 0
    committed = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    assert "already initialized" in capsys.readouterr().err
    assert tree_digest(checkout) == committed


@pytest.mark.parametrize(("path", "rule"), [
    ("Example-Owner/my-app-", "origin's repository: 'my-app-' must start and end with a letter or digit"),
    ("Example-Owner/my__app", "origin's repository: 'my__app' gives the slug 'my--app', which must be at most 64 characters"),
    ("Example-Owner/spa-template-trial", "origin's repository: 'spa-template-trial' contains 'spa-template' or 'SPA Template'"),
    ("example..owner/app", "origin's owner: 'example..owner' must start and end with a letter or digit"),
], ids=["separators", "slug", "sentinel", "owner-separators"])  # parse_origin admits only the character set, so that rule cannot fail here
def test_invalid_origin_repository_is_reported_as_an_origin_problem(make_checkout, capsys, path, rule):
    checkout = make_checkout(f"https://github.com/{path}.git")
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "origin" in err and "git remote set-url" in err and "--repo" not in err
    assert rule in err
    assert tree_digest(checkout) == before


def test_initialized_checkout_is_rejected_before_asking_for_a_name(make_checkout, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    assert main(ARGS, root=checkout) == 0
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert main([], root=checkout) == 1
    assert "already initialized" in capsys.readouterr().err


def test_tracked_submodule_is_rejected(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    (checkout / "sub").mkdir()
    git(checkout, "update-index", "--add", "--cacheinfo", f"160000,{git(checkout, 'rev-parse', 'HEAD').strip()},sub")
    git(checkout, "commit", "-qm", "chore: add a submodule")
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "error: sub:" in err and "submodule" in err
    assert tree_digest(checkout) == before


def test_file_where_an_application_directory_belongs_is_rejected(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    (checkout / ".git/info/exclude").write_text("/scripts\n")
    (checkout / "scripts").write_text("local\n")
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    assert "error: scripts/hello.sh: scripts " in capsys.readouterr().err
    assert tree_digest(checkout) == before


def test_in_place_keeps_ignored_files(make_checkout):
    checkout = make_checkout(APP_ORIGINS["https"])
    cache = checkout / "initializer/__pycache__/init_project.pyc"
    cache.parent.mkdir()
    cache.write_bytes(b"cached")
    assert main(ARGS, root=checkout) == 0
    assert cache.read_bytes() == b"cached"


def assert_restored(checkout, before, stage):
    after = tree_digest(checkout)
    # git restore refreshes the index's stat cache (E1-14); its entries are compared through ls-files --stage
    assert {k: v for k, v in after.items() if k != ".git/index"} == {k: v for k, v in before.items() if k != ".git/index"}
    assert git(checkout, "ls-files", "--stage") == stage
    assert git(checkout, "status", "--porcelain") == ""


def test_in_place_write_error_rolls_back(make_checkout, fail_write, capsys, fake_gh):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(OSError("disk full"))
    assert main(ARGS, root=checkout) == 1
    assert "disk full" in capsys.readouterr().err
    assert_restored(checkout, before, stage)
    assert "feat: initial application" not in git(checkout, "log", "--format=%s") and fake_gh.read_text(encoding="utf-8") == ""


def test_in_place_interrupt_rolls_back(make_checkout, fail_write):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        main(ARGS, root=checkout)
    assert_restored(checkout, before, stage)


def test_failed_rollback_prints_recovery_commands(make_checkout, fail_write, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    fail_write(OSError("disk full"))
    real_git = init_project.git

    def git_failing_restore(cwd, *args):
        if args[:1] == ("restore",):
            raise InitError("restore failed")
        return real_git(cwd, *args)

    monkeypatch.setattr(init_project, "git", git_failing_restore)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "git restore --source=HEAD --staged --worktree -- ." in err and "git clean -fd" in err
    assert "restore failed" in err.partition("Restore the checkout with:")[0]
    assert "disk full" in err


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


def test_ignored_symlinked_ancestor_is_rejected(make_checkout, tmp_path, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (checkout / ".git/info/exclude").write_text("/backend\n")
    (checkout / "backend").symlink_to(scratch)
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    assert "backend on this path is a file or a symbolic link" in capsys.readouterr().err
    assert tree_digest(checkout) == before
    assert not any(scratch.iterdir())


def test_rollback_removes_new_files_that_excludes_match(make_checkout, fail_write):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    first = next(iter(render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))))  # fail_write lets only this write through
    (checkout / ".git/info/exclude").write_text(f"/{first}\n")
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(OSError("disk full"))
    assert main(ARGS, root=checkout) == 1
    assert_restored(checkout, before, stage)


def test_rollback_keeps_an_empty_untracked_directory(make_checkout, fail_write):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    (checkout / "keep-me").mkdir()  # git status cannot see an empty directory, so the run accepts the checkout
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(OSError("disk full"))
    assert main(ARGS, root=checkout) == 1
    assert (checkout / "keep-me").is_dir()
    assert_restored(checkout, before, stage)


def test_rollback_reports_what_it_did_not_create(make_checkout, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])

    def write(path, data, mode):
        (checkout / "foreign.txt").write_text("not the run's\n")
        raise OSError("disk full")

    monkeypatch.setattr(init_project, "write_file", write)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "?? foreign.txt" in err.partition("Restore the checkout with:")[0] and "disk full" in err
    assert (checkout / "foreign.txt").read_text() == "not the run's\n"


def test_failed_removal_still_restores_every_tracked_file(make_checkout, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    stage = git(checkout, "ls-files", "--stage")
    real = init_project.write_file

    def write(path, data, mode):
        if (checkout / "backend").exists():  # something else writes into the directory the run created, so its rmdir fails
            (checkout / "backend/foreign.txt").write_text("not the run's\n")
            raise OSError("disk full")
        real(path, data, mode)

    monkeypatch.setattr(init_project, "write_file", write)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert git(checkout, "ls-files", "--stage") == stage
    assert git(checkout, "status", "--porcelain") == "?? backend/\n"  # every tracked file is back as committed
    assert (checkout / "backend/foreign.txt").read_text() == "not the run's\n"
    assert "deletes the untracked entries listed above" in err
    assert "Restore the checkout with:\ngit restore --source=HEAD --staged --worktree -- .\ngit clean -fd\nerror: disk full" in err


def test_interrupt_between_rollback_steps_still_restores(make_checkout, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    stage = git(checkout, "ls-files", "--stage")
    real_write, real_lexists = init_project.write_file, init_project.os.path.lexists
    failed = []

    def write(path, data, mode):
        if (checkout / "backend").exists():  # fail once the run has created a directory, so the rollback has one to remove
            failed.append(True)
            raise OSError("disk full")
        real_write(path, data, mode)

    def lexists(path):
        if failed:
            raise KeyboardInterrupt  # a second Ctrl-C landing between two rollback steps
        return real_lexists(path)

    with monkeypatch.context() as patch:
        patch.setattr(init_project, "write_file", write)
        patch.setattr(init_project.os.path, "lexists", lexists)
        try:
            status = main(ARGS, root=checkout)
        except KeyboardInterrupt:
            pytest.fail("the second interrupt escaped the rollback")  # fail this test instead of aborting the session
    assert status == 1  # main handled the original OSError
    err = capsys.readouterr().err
    assert "KeyboardInterrupt" in err.partition("Restore the checkout with:")[0] and "listed above" not in err
    assert "Restore the checkout with:\ngit restore --source=HEAD --staged --worktree -- .\ngit clean -fd\nerror: disk full" in err
    assert git(checkout, "ls-files", "--stage") == stage
    assert git(checkout, "status", "--porcelain") == ""  # every tracked file is back; status cannot see the empty directories left behind


def test_rollback_removes_directories_it_created_that_excludes_match(make_checkout, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    (checkout / ".git/info/exclude").write_text("/backend/\n")
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    real = init_project.write_file

    def write(path, data, mode):
        if (checkout / "backend").exists():  # fail on the first write after the run created backend, whatever the file order
            raise OSError("disk full")
        real(path, data, mode)

    monkeypatch.setattr(init_project, "write_file", write)
    assert main(ARGS, root=checkout) == 1  # 0 here means the run never created backend, so the test would check nothing
    assert "disk full" in capsys.readouterr().err  # the injected failure, not some earlier rejection
    assert not (checkout / "backend").exists()
    assert_restored(checkout, before, stage)
