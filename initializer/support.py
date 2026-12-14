import hashlib
import io
import os
import shutil
import stat
from collections.abc import Mapping
from pathlib import Path

from init_project import TEMPLATE_ONLY, Identifiers, git, transform

REPO_ROOT = Path(__file__).resolve().parents[1]

EXAMPLE_OWNER = "Example-Owner"
EXAMPLE_REPO = "Example.App_Name"
EXAMPLE_SLUG = "example-app-name"
EXAMPLE_IMAGE = "ghcr.io/example-owner/example.app_name"

TEMPLATE_ORIGIN = "https://github.com/trackness/spa-react-python.git"
APP_ORIGIN = "https://github.com/Example-Owner/Example.App_Name.git"

VERIFY_OWNER = "Verify-Owner"
VERIFY_REPO = "Verify.Max__Length--Repository-" + "x" * 69  # 100 characters

EXTRA_FILES = {
    ".github/workflows/identity-fixture.yml": (b"name: SPA React Python\nenv:\n  IMAGE: ghcr.io/trackness/spa-react-python\n  SLUG: spa-react-python\n", 0o644),
    "scripts/hello.sh": (b"#!/bin/sh\necho spa-react-python\n", 0o755),
    # not UTF-8, so init leaves it byte for byte, the slug in it included
    "assets/logo.bin": (b"\x89PNG\r\n\x1a\n\x00\xff\xfe\xfd spa-react-python", 0o644),
}


class FakeTerminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def copy_checkout(dest: Path, origin: str, extra: Mapping[str, tuple[bytes, int]] | None = None) -> Path:
    """Copy the checkout under test (cached plus untracked, minus ignored) into dest as a fresh git repository."""
    for relative in filter(None, git(REPO_ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")):
        source = REPO_ROOT / relative
        if source.is_symlink() or source.is_file():
            (dest / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest / relative, follow_symlinks=False)
    for relative, (data, mode) in (extra or {}).items():
        (dest / relative).parent.mkdir(parents=True, exist_ok=True)
        (dest / relative).write_bytes(data)
        (dest / relative).chmod(mode)
    git(dest, "init", "--initial-branch=main")
    git(dest, "remote", "add", "origin", origin)
    git(dest, "add", "-A")
    git(dest, "commit", "-m", "chore: copy template checkout")
    return dest


def tree_digest(root: Path) -> dict[str, str]:
    """Every directory, file and symlink under root, .git included, without following symlinks."""
    digest = {}
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            value = f"link:{os.readlink(path)}"
        elif stat.S_ISDIR(info.st_mode):
            value = "dir"
        else:
            value = f"{hashlib.sha256(path.read_bytes()).hexdigest()} {stat.S_IMODE(info.st_mode):o}"
        digest[path.relative_to(root).as_posix()] = value
    return digest


def file_mode(st_mode: int) -> int:
    """The mode git records: executable if any execute bit is set."""
    return 0o755 if st_mode & 0o111 else 0o644


def file_map(root: Path) -> dict[str, tuple[bytes, int]]:
    """Every regular file outside .git/, with its bytes and the mode git records."""
    return {
        path.relative_to(root).as_posix(): (path.read_bytes(), file_mode(path.lstat().st_mode))
        for path in root.rglob("*")
        if stat.S_ISREG(path.lstat().st_mode) and ".git" not in path.relative_to(root).parts[:1]
    }


def initialized(root: Path, ids: Identifiers) -> dict[str, tuple[bytes, int]]:
    """What in-place init should leave in root: its files but the template-only ones, with transform()'s changes and the same modes."""
    files = {path: entry for path, entry in file_map(root).items() if not any(path == only or path.startswith(f"{only.rstrip('/')}/") for only in TEMPLATE_ONLY)}
    return files | {path: (data, files[path][1]) for path, data in transform(root, ids).items()}
