"""Turn template/ into a new React + FastAPI application (standard library only)."""

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

IMAGE_SENTINEL = "ghcr.io/spa-template-owner/spa-template-app"
NAME_SENTINEL = "SPA Template App"
SLUG_SENTINEL = "spa-template-app"
# The one absence pattern, applied to encoded inputs and to output bytes.
SENTINEL_TEXT = re.compile(rb"spa[- ]template", re.IGNORECASE)

# GitHub path-segment shape for owner and repo.
SEGMENT = r"[A-Za-z0-9._-]+"
OCI_COMPONENT = r"[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*"
SLUG = r"[a-z0-9]+(-[a-z0-9]+)*"
MAX_LENGTH = 64

# The canonical template identity; mode selection never reads the directory name or the current remote.
TEMPLATE_IDENTITY = ("trackness", "spa-react-python")
GITHUB_SSH_HOSTS = frozenset({"github.com", "ssh.github.com"})


class InitError(Exception):
    """The message is the user-facing error."""


@dataclass(frozen=True)
class Identifiers:
    name: str
    slug: str
    image: str


def _reject_sentinel(flag: str, value: str, found: str | None = None) -> None:
    if SENTINEL_TEXT.search(value.encode()):
        shown = repr(value) if found is None else f"{found!r} (derived slug {value!r})"
        raise InitError(f"{flag}: {shown} contains 'spa-template' or 'SPA Template', which the template reserves for its own identity. Choose a different value.")


def _check_name(name: str) -> None:
    if len(name) > MAX_LENGTH or name.endswith(" ") or not re.fullmatch(r"\w[\w .-]*", name):
        raise InitError(f"--name: {name!r} must be 1-{MAX_LENGTH} characters: letters, digits, spaces, '.', '_' or '-', starting with a letter or digit and not ending with a space. Pass a name that follows this rule.")
    _reject_sentinel("--name", name)


def _check_segment(flag: str, value: str) -> None:
    if not re.fullmatch(SEGMENT, value) or not re.fullmatch(OCI_COMPONENT, value.lower()):
        raise InitError(f"{flag}: {value!r} must use only letters, digits, '.', '_' and '-', start and end with a letter or digit, and not repeat separators (a single '_' or '__' is allowed). Pass a value that follows this rule.")
    _reject_sentinel(flag, value)


def derive(name: str, owner: str, repo: str) -> Identifiers:
    _check_name(name)
    _check_segment("--owner", owner)
    _check_segment("--repo", repo)
    slug = repo.lower().replace(".", "-").replace("_", "-")
    if len(slug) > MAX_LENGTH or not re.fullmatch(SLUG, slug):
        raise InitError(f"--repo: {repo!r} gives the slug {slug!r}, which must be at most {MAX_LENGTH} characters of lowercase letters and digits joined by single '-'. Choose a repository name that derives a valid slug.")
    _reject_sentinel("--repo", slug, found=repo)
    return Identifiers(name, slug, f"ghcr.io/{owner.lower()}/{repo.lower()}")


def redact(url: str) -> str:
    return re.sub(r"(?<=://)[^@/]*@", "***@", url)


def ssh_hostname(host: str) -> str:
    """The hostname `ssh -G` resolves for host, so ~/.ssh/config aliases of GitHub are recognised."""
    try:
        result = subprocess.run(["ssh", "-G", host], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return host.lower()
    for line in result.stdout.splitlines():
        if line.startswith("hostname "):
            return line.removeprefix("hostname ").strip().lower()
    return host.lower()


def _origin_error(url: str) -> InitError:
    return InitError(
        f"origin: cannot determine a GitHub owner and repository from {redact(url)!r}. "
        "Set origin to one of https://github.com/<owner>/<repo>, git@github.com:<owner>/<repo> "
        "or ssh://git@github.com/<owner>/<repo> (a ~/.ssh/config alias of github.com also works), "
        "for example with `git remote set-url origin <url>`."
    )


def parse_origin(url: str) -> tuple[str, str]:
    """Return the lowercased (owner, repo) of a GitHub origin URL."""
    ssh_user = r"(?:[^@/:]+@)?"
    host = r"([A-Za-z0-9][A-Za-z0-9._-]*)"
    path = rf"({SEGMENT})/({SEGMENT})/?"
    if match := re.fullmatch(rf"https://github\.com/{path}", url):
        owner, repo = match.groups()
    elif match := re.fullmatch(rf"ssh://{ssh_user}{host}(?::\d+)?/{path}", url) or re.fullmatch(rf"{ssh_user}{host}:{path}", url):
        ssh_host, owner, repo = match.groups()
        if ssh_host.lower() not in GITHUB_SSH_HOSTS and ssh_hostname(ssh_host) not in GITHUB_SSH_HOSTS:
            raise _origin_error(url)
    else:
        raise _origin_error(url)
    repo = repo.removesuffix(".git")
    if not repo:
        raise _origin_error(url)
    return owner.lower(), repo.lower()


def git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return stdout; --no-optional-locks keeps read-only calls from rewriting the index."""
    command = ["git", "--no-optional-locks", *args]
    result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise InitError(f"`{' '.join(command)}` failed in {cwd}: {result.stderr.strip()}. Fix the cause git reports and run the command again.")
    return result.stdout


def file_mode(st_mode: int) -> int:
    """The one mode rule for application files: executable if any execute bit is set."""
    return 0o755 if st_mode & 0o111 else 0o644


def render(root: Path, ids: Identifiers) -> dict[str, tuple[bytes, int]]:
    """Map each application-relative POSIX path to its substituted bytes and mode, from root's template/ working tree."""
    listed = dict.fromkeys(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "template/").split("\0"))
    files: dict[str, tuple[bytes, int]] = {}
    for source in listed:
        if not source or not (root / source).is_file():
            continue
        target = source.removeprefix("template/")
        if target == "AGENTS.md.tmpl":
            target = "AGENTS.md"
        if target in files:
            raise InitError(f"{target}: two files under template/ map to this output path. Remove one of them.")
        data = (root / source).read_bytes()
        try:
            data = data.decode().replace(IMAGE_SENTINEL, ids.image).replace(NAME_SENTINEL, ids.name).replace(SLUG_SENTINEL, ids.slug).encode()
        except UnicodeDecodeError:
            pass
        if SENTINEL_TEXT.search(data):
            raise InitError(f"{target}: still contains 'spa-template' or 'SPA Template' after substitution. Write the identity only as the three sentinels in template/ files.")
        files[target] = (data, file_mode((root / source).stat().st_mode))
    if "AGENTS.md" not in files:
        raise InitError(f"{root}: template/AGENTS.md.tmpl is missing, so this checkout is already initialized or has no template/ sources. Run init in a fresh checkout of the template.")
    return files


def ask(value: str | None, flag: str) -> str:
    if value is not None:
        return value
    if sys.stdin.isatty():
        try:
            return input(f"{flag}: ")
        except EOFError:
            pass
    raise InitError(f"--{flag}: no value given and no terminal to ask on. Pass --{flag} <value>.")


def read_origin(root: Path) -> str:
    try:
        return git(root, "remote", "get-url", "origin").strip()
    except InitError as error:
        raise InitError(
            f"origin: cannot read the origin remote of {root}: {error}. "
            "Run init from a git checkout whose origin is one of https://github.com/<owner>/<repo>, "
            "git@github.com:<owner>/<repo> or ssh://git@github.com/<owner>/<repo>, "
            "for example after `git remote add origin <url>`."
        ) from error


def write_file(path: Path, data: bytes, mode: int) -> None:
    """The only function that writes an application file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(mode)


def write_adjacent(dest: Path, files: Mapping[str, tuple[bytes, int]]) -> None:
    """Create dest as a fresh repository holding files; remove dest again if anything fails."""
    dest.mkdir()
    try:
        git(dest, "init", "--initial-branch=main")
        for relative, (data, mode) in files.items():
            write_file(dest / relative, data, mode)
    except BaseException:
        shutil.rmtree(dest)
        raise


def _run(argv: Sequence[str] | None, root: Path) -> None:
    parser = argparse.ArgumentParser(prog="task init --", description="Create an application from template/.")
    parser.add_argument("--name", help="application name")
    parser.add_argument("--owner", help="GitHub owner (adjacent mode)")
    parser.add_argument("--repo", help="GitHub repository (adjacent mode)")
    args = parser.parse_args(argv)
    owner, repo = parse_origin(read_origin(root))
    if (owner, repo) != TEMPLATE_IDENTITY:
        raise InitError(f"origin: {owner}/{repo} is not the template, so this would initialize the checkout in place, which is not available yet. Run init in a fresh checkout of {'/'.join(TEMPLATE_IDENTITY)}.")
    ids = derive(ask(args.name, "name"), ask(args.owner, "owner"), ask(args.repo, "repo"))
    dest = root.parent / ids.slug
    if os.path.lexists(dest):
        raise InitError(f"{dest}: already exists. Remove it or choose a different --repo.")
    write_adjacent(dest, render(root, ids))
    print(f"Created {dest}\nNext: cd {dest}, add a remote with `git remote add origin <url>`, then commit.")


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    try:
        _run(argv, Path.cwd() if root is None else root)
    except (InitError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
