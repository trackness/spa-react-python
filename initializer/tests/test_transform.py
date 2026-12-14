import re

import pytest

from init_project import InitError, derive, main, rename, strip_blocks
from support import APP_ORIGIN, EXAMPLE_OWNER, EXAMPLE_REPO, EXTRA_FILES, REPO_ROOT, file_map, tree_digest

IDS = derive(EXAMPLE_OWNER, EXAMPLE_REPO)
MARKER = re.compile(rb"^\s*(#|<!--) (>>>|<<<) template( -->)?\s*$", re.MULTILINE)
MARKED_FILES = {
    "docs/marked.md": (b"# Guide\n<!-- >>> template -->\nfor the template only\n<!-- <<< template -->\nfor everyone\n", 0o644),
    "config/marked.yml": (b"keep: 1\n  # >>> template\ndrop: 2\n  # <<< template\n", 0o644),
}


def test_init_removes_template_only_files(make_checkout):
    checkout = make_checkout(APP_ORIGIN)
    assert main([], root=checkout) == 0
    assert not any((checkout / path).exists() for path in ("initializer", "LICENSE", "SECURITY.md"))


def test_init_leaves_no_marker_lines(make_checkout):
    checkout = make_checkout(APP_ORIGIN, extra=MARKED_FILES)
    assert main([], root=checkout) == 0
    assert [path for path, (data, _) in file_map(checkout).items() if MARKER.search(data)] == []
    assert (checkout / "docs/marked.md").read_bytes() == b"# Guide\nfor everyone\n"
    assert (checkout / "config/marked.yml").read_bytes() == b"keep: 1\n"


def test_init_leaves_no_template_identity(make_checkout):
    checkout = make_checkout(APP_ORIGIN, extra=EXTRA_FILES)
    assert main([], root=checkout) == 0
    texts = {path: data.replace(b"trackness/spa-react-python", b"") for path, (data, _) in file_map(checkout).items() if path != "assets/logo.bin"}
    assert [path for path, data in texts.items() if re.search(rb"SPA React Python|ghcr\.io/trackness/spa-react-python|spa-react-python", data)] == []


def test_init_keeps_template_references(make_checkout):
    checkout = make_checkout("https://github.com/Other/spa-react-python.git")
    assert main([], root=checkout) == 0
    for path in ("THIRD-PARTY-NOTICES", "README.md"):
        assert "https://github.com/trackness/spa-react-python" in (checkout / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("line", [
    "Write `# >>> template` on a line of its own.\n",
    "x: 1  # >>> template\n",
    "# >>> template and more\n",
    "#>>> template\n",
    "<!-- >>> template --> trailing\n",
])
def test_marker_text_mid_line_is_not_a_marker(line):
    assert strip_blocks(f"before\n{line}after\n", "notes.md") == f"before\n{line}after\n"


def test_crlf_and_trailing_space_markers_are_stripped():
    text = "keep\r\n  # >>> template \t\r\ndrop\r\n# <<< template  \r\n<!-- >>> template -->\t\ndrop\n\t<!-- <<< template -->\nend\r\n"
    assert strip_blocks(text, "notes.md") == "keep\r\nend\r\n"


@pytest.mark.parametrize(("text", "line"), [
    ("a\n# >>> template\nb\n", 2),
    ("a\nb\n# <<< template\n", 3),
    ("# >>> template\n# >>> template\n# <<< template\n# <<< template\n", 2),
])
def test_unpaired_or_nested_marker_names_the_file_and_line(text, line):
    with pytest.raises(InitError, match=rf"^docs/x\.md:{line}: "):
        strip_blocks(text, "docs/x.md")


def test_unpaired_marker_is_refused_before_any_change(make_checkout, capsys, fake_gh):
    checkout = make_checkout(APP_ORIGIN, extra={**MARKED_FILES, "docs/unpaired.md": (b"one\ntwo\n<!-- >>> template -->\nthree\n", 0o644)})
    before = tree_digest(checkout)
    assert main([], root=checkout) == 1
    assert "docs/unpaired.md:3: " in capsys.readouterr().err
    assert tree_digest(checkout) == before
    assert fake_gh.read_text(encoding="utf-8") == ""


def test_binary_files_are_unchanged(make_checkout):
    checkout = make_checkout(APP_ORIGIN, extra=EXTRA_FILES)
    assert main([], root=checkout) == 0
    assert file_map(checkout)["assets/logo.bin"] == EXTRA_FILES["assets/logo.bin"]


def test_replacement_order(make_checkout):
    checkout = make_checkout(APP_ORIGIN, extra=EXTRA_FILES)
    assert main([], root=checkout) == 0
    files = file_map(checkout)
    assert files[".github/workflows/identity-fixture.yml"] == (b"name: Example.App_Name\nenv:\n  IMAGE: ghcr.io/example-owner/example.app_name\n  SLUG: example-app-name\n", 0o644)
    assert files["scripts/hello.sh"] == (b"#!/bin/sh\necho example-app-name\n", 0o755)


def test_notices_carry_the_template_licence(make_checkout):
    checkout = make_checkout(APP_ORIGIN)
    assert main([], root=checkout) == 0
    notices = (checkout / "THIRD-PARTY-NOTICES").read_text(encoding="utf-8")
    assert "https://github.com/trackness/spa-react-python" in notices.split("\n\n", 1)[0]
    assert (REPO_ROOT / "LICENSE").read_text(encoding="utf-8") in notices


@pytest.mark.parametrize(("owner", "repo", "slug", "image"), [
    ("acme", "my-spa-react-python", "my-spa-react-python", "ghcr.io/acme/my-spa-react-python"),
    ("trackness", "spa-react-python-demo", "spa-react-python-demo", "ghcr.io/trackness/spa-react-python-demo"),
])
def test_a_repository_name_holding_the_slug_is_not_renamed_again(owner, repo, slug, image):
    text = "name: SPA React Python\nimage: ghcr.io/trackness/spa-react-python\nslug: spa-react-python\n"
    assert rename(text, derive(owner, repo)) == f"name: {repo}\nimage: {image}\nslug: {slug}\n"
