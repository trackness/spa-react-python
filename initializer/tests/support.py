import hashlib
import io
import os
import shutil
import stat
from collections.abc import Mapping
from pathlib import Path

from init_project import file_mode, git

REPO_ROOT = Path(__file__).resolve().parents[2]

EXAMPLE_NAME = "Example Café App"
EXAMPLE_OWNER = "Example-Owner"
EXAMPLE_REPO = "Example.App_Name"
EXAMPLE_SLUG = "example-app-name"
EXAMPLE_IMAGE = "ghcr.io/example-owner/example.app_name"

TEMPLATE_ORIGINS = {
    "https": "https://github.com/trackness/spa-react-python.git",
    "scp": "git@github.com:trackness/spa-react-python.git",
    "ssh": "ssh://git@github.com/trackness/spa-react-python.git",
}
APP_ORIGINS = {
    "https": "https://github.com/Example-Owner/Example.App_Name.git",
    "scp": "git@github.com:Example-Owner/Example.App_Name.git",
    "ssh": "ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git",
}
TEMPLATE_ORIGIN = TEMPLATE_ORIGINS["https"]

VERIFY_NAME = "Ærøskøbing Café " + "漢字" * 24
VERIFY_OWNER = "Verify-Owner"
VERIFY_REPO = "Verify.Max_Length-Repository-" + "x" * 35
VERIFY_SLUG = "verify-max-length-repository-" + "x" * 35

PJ06_FILES = {
    "template/.github/workflows/pj06-fixture.yml": (b"name: SPA Template App\nenv:\n  IMAGE: ghcr.io/spa-template-owner/spa-template-app\n  SLUG: spa-template-app\n", 0o644),
    "template/scripts/hello.sh": (b"#!/bin/sh\necho spa-template-app\n", 0o755),
    "template/assets/logo.bin": (b"\x89PNG\r\n\x1a\n\x00\xff\xfe\xfd", 0o644),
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
            if not source.is_symlink():  # a clone made under umask 002 holds 0664 files that git restore would not reproduce
                (dest / relative).chmod(file_mode(source.stat().st_mode))
    for relative, (data, mode) in (extra or {}).items():
        (dest / relative).parent.mkdir(parents=True, exist_ok=True)
        (dest / relative).write_bytes(data)
        (dest / relative).chmod(mode)
    git(dest, "init", "--initial-branch=main")
    git(dest, "config", "user.name", "Test User")
    git(dest, "config", "user.email", "test@example.com")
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


def file_map(root: Path) -> dict[str, tuple[bytes, int]]:
    """Every regular file outside .git/, in render()'s shape."""
    return {
        path.relative_to(root).as_posix(): (path.read_bytes(), file_mode(path.lstat().st_mode))
        for path in root.rglob("*")
        if stat.S_ISREG(path.lstat().st_mode) and ".git" not in path.relative_to(root).parts[:1]
    }
