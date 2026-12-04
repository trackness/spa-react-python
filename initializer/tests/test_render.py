import pytest

from init_project import SENTINEL_TEXT, InitError, derive, file_mode, git, render
from support import EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, PJ06_FILES, REPO_ROOT, TEMPLATE_ORIGIN

IDS = derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO)


def test_render_reroots_template_and_renames_agents(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN), IDS)
    assert {"README.md", "AGENTS.md", "Taskfile.yml", "THIRD-PARTY-NOTICES", ".gitignore"} <= files.keys()
    assert not any(p.startswith(("template/", "initializer/")) or p.endswith(".tmpl") for p in files)
    assert files["README.md"][0].startswith("# Example Café App\n".encode())


def test_render_substitutes_image_before_name_and_slug(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES), IDS)
    expected = "name: Example Café App\nenv:\n  IMAGE: ghcr.io/example-owner/example.app_name\n  SLUG: example-app-name\n"
    assert files[".github/workflows/pj06-fixture.yml"] == (expected.encode(), 0o644)


def test_render_copies_binary_bytes_and_keeps_executable_bit(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES), IDS)
    assert files["assets/logo.bin"] == PJ06_FILES["template/assets/logo.bin"]
    assert files["scripts/hello.sh"] == (b"#!/bin/sh\necho example-app-name\n", 0o755)


def test_rendered_template_holds_no_template_identity(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN), IDS)
    assert not [path for path in files if SENTINEL_TEXT.search(path.encode())]
    assert not [path for path, (data, _) in files.items() if SENTINEL_TEXT.search(data)]


def test_render_reads_the_working_tree(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES)
    (checkout / "template/untracked.txt").write_text("SPA Template App\n", encoding="utf-8")
    (checkout / "template/__pycache__").mkdir()
    (checkout / "template/__pycache__/x.pyc").write_bytes(b"\0")
    (checkout / "template/assets/logo.bin").unlink()
    files = render(checkout, IDS)
    assert files["untracked.txt"] == ("Example Café App\n".encode(), 0o644)
    assert "__pycache__/x.pyc" not in files and "assets/logo.bin" not in files


@pytest.mark.parametrize(("path", "content", "message"), [
    ("template/stray.txt", b"spa template app\n", "stray.txt"),
    ("template/AGENTS.md", b"duplicate\n", "AGENTS.md"),
    ("template/bad.bin", b"\xff\xfe spa-template", "bad.bin"),
    ("template/spa-template-app.txt", b"harmless\n", "spa-template-app.txt"),
], ids=["sentinel-survives", "two-sources-one-path", "sentinel-in-binary", "sentinel-in-path"])
def test_render_rejects(make_checkout, path, content, message):
    with pytest.raises(InitError, match=message):
        render(make_checkout(TEMPLATE_ORIGIN, extra={path: (content, 0o644)}), IDS)


def test_render_names_both_sources_of_a_duplicate_output_path(make_checkout):
    with pytest.raises(InitError) as error:
        render(make_checkout(TEMPLATE_ORIGIN, extra={"template/AGENTS.md": (b"duplicate\n", 0o644)}), IDS)
    assert "template/AGENTS.md and template/AGENTS.md.tmpl" in str(error.value)


def test_render_keeps_a_carriage_return_in_a_file_name(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN, extra={"template/a\rb.txt": (b"text\n", 0o644)}), IDS)
    assert files["a\rb.txt"] == (b"text\n", 0o644)


@pytest.mark.parametrize("target", ["README.md", "../docs", "{outside}", "missing"], ids=["file", "directory", "outside", "dangling"])
def test_render_rejects_symlink_sources(make_checkout, tmp_path, target):
    (tmp_path / "outside.txt").write_text("outside\n")
    checkout = make_checkout(TEMPLATE_ORIGIN)
    (checkout / "template/link").symlink_to(target.format(outside=tmp_path / "outside.txt"))
    with pytest.raises(InitError, match="template/link"):
        render(checkout, IDS)


def test_file_mode_counts_any_execute_bit():
    assert file_mode(0o100644 | 0o010) == file_mode(0o100644 | 0o001) == 0o755
    assert file_mode(0o100644) == 0o644


def test_render_lists_a_conflicted_file_once(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    git(checkout, "switch", "-q", "-c", "other")
    (checkout / "template/README.md").write_text("other\n")
    git(checkout, "commit", "-qam", "docs: change the README on other")
    git(checkout, "switch", "-q", "main")
    (checkout / "template/README.md").write_text("main\n")
    git(checkout, "commit", "-qam", "docs: change the README on main")
    with pytest.raises(InitError):
        git(checkout, "merge", "other")
    assert git(checkout, "ls-files", "template/README.md").splitlines() == ["template/README.md"] * 3  # one entry per merge stage
    assert "README.md" in render(checkout, IDS)


def test_render_reports_a_checkout_without_the_agents_template_as_initialized(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    git(checkout, "rm", "-r", "-q", "template")
    git(checkout, "commit", "-qm", "chore: remove template")
    with pytest.raises(InitError, match="already initialized"):
        render(checkout, IDS)


def test_notices_carry_the_template_licence(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN), IDS)
    notices = files["THIRD-PARTY-NOTICES"][0].decode()
    assert "https://github.com/trackness/spa-react-python" in notices.split("\n\n", 1)[0]
    assert (REPO_ROOT / "LICENSE").read_text(encoding="utf-8") in notices
    assert "LICENSE" not in files
