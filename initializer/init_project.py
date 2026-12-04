"""Turn template/ into a new React + FastAPI application (standard library only)."""

import argparse
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

IMAGE_SENTINEL = "ghcr.io/spa-template-owner/spa-template-app"
NAME_SENTINEL = "SPA Template App"
SLUG_SENTINEL = "spa-template-app"
# The template's own identity, which no rendered output may contain.
SENTINEL_TEXT = re.compile(rb"spa[- ]template", re.IGNORECASE)

# GitHub path-segment shape for owner and repo.
SEGMENT = r"[A-Za-z0-9._-]+"
OCI_COMPONENT = r"[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*"
SLUG = r"[a-z0-9]+(-[a-z0-9]+)*"
MAX_LENGTH = 64

# The canonical template identity; mode selection never reads the directory name or the current remote.
TEMPLATE_IDENTITY = ("trackness", "spa-react-python")


class InitError(Exception):
    """The message is the user-facing error."""


@dataclass(frozen=True)
class Identifiers:
    name: str
    slug: str
    image: str


def _check_segment(flag: str, value: str, advice: str | None = None) -> None:
    if not re.fullmatch(SEGMENT, value):
        raise InitError(f"{flag}: {value!r} must be non-empty and use only letters, digits, '.', '_' and '-'. {advice or 'Pass a value that follows this rule.'}")
    if not re.fullmatch(OCI_COMPONENT, value.lower()):
        raise InitError(f"{flag}: {value!r} must start and end with a letter or digit, and separate them only with '.', '_', '__' or one or more '-'. {advice or 'Pass a value that follows this rule.'}")


def _derive_slug(flag: str, repo: str, advice: str | None = None) -> str:
    slug = repo.lower().replace(".", "-").replace("_", "-")
    if len(slug) > MAX_LENGTH or not re.fullmatch(SLUG, slug):
        raise InitError(f"{flag}: {repo!r} gives the slug {slug!r}, which must be at most {MAX_LENGTH} characters of lowercase letters and digits joined by single '-'. {advice or 'Choose a repository name that derives a valid slug.'}")
    return slug


def derive(owner: str, repo: str, owner_label: str = "owner", repo_label: str = "--repo", advice: str | None = None) -> Identifiers:
    """The application's identifiers; its name is the repository's name exactly as given."""
    _check_segment(owner_label, owner, advice)
    _check_segment(repo_label, repo, advice)
    return Identifiers(repo, _derive_slug(repo_label, repo, advice), f"ghcr.io/{owner.lower()}/{repo.lower()}")


def redact(url: str) -> str:
    return re.sub(r"(?<=://)[^/]*@", "***@", url)


def _origin_error(url: str) -> InitError:
    return InitError(
        f"origin: cannot determine a GitHub owner and repository from {redact(url)!r}. "
        "Set origin to one of https://github.com/<owner>/<repo>, git@github.com:<owner>/<repo>, "
        "ssh://git@github.com/<owner>/<repo> or ssh://git@ssh.github.com:443/<owner>/<repo>, "
        "for example with `git remote set-url origin <url>`."
    )


def parse_origin(url: str) -> tuple[str, str]:
    """Return the (owner, repo) of a GitHub origin URL, in origin's case."""
    ssh_user = r"(?:[^@/:]+@)?"
    host = r"(?i:(?:ssh\.)?github\.com)"
    path = rf"({SEGMENT})/({SEGMENT})/?"
    if match := re.fullmatch(rf"https://(?i:github\.com)/{path}", url):
        owner, repo = match.groups()
    elif match := re.fullmatch(rf"ssh://{ssh_user}{host}(?::\d+)?/{path}", url) or re.fullmatch(rf"{ssh_user}{host}:{path}", url):
        owner, repo = match.groups()
    else:
        raise _origin_error(url)
    repo = repo.removesuffix(".git")
    if not repo:
        raise _origin_error(url)
    return owner, repo


def git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return stdout."""
    command = ["git", *args]
    result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise InitError(f"`{' '.join(command)}` failed in {cwd}: {result.stderr.strip()}. Fix the cause git reports and run the command again.")
    return result.stdout


def file_mode(st_mode: int) -> int:
    """The one mode rule for application files: executable if any execute bit is set."""
    return 0o755 if st_mode & 0o111 else 0o644


def render(root: Path, ids: Identifiers) -> dict[str, tuple[bytes, int]]:
    """Map each application-relative POSIX path to its substituted bytes and mode, from root's template/ working tree."""
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--deduplicate", "--", "template/").split("\0")
    files: dict[str, tuple[bytes, int]] = {}
    for source in filter(None, listed):
        if not (root / source).is_file():
            continue
        target = source.removeprefix("template/")
        if target == "AGENTS.md.tmpl":
            target = "AGENTS.md"
        data = (root / source).read_bytes()
        try:
            data = data.decode().replace(IMAGE_SENTINEL, ids.image).replace(NAME_SENTINEL, ids.name).replace(SLUG_SENTINEL, ids.slug).encode()
        except UnicodeDecodeError:
            pass
        files[target] = (data, file_mode((root / source).stat().st_mode))
    return files


def ask(prompt: str, flag: str) -> str:
    if sys.stdin.isatty():
        try:
            return input(prompt)
        except EOFError:
            pass
    raise InitError(f"{flag}: no value given and no terminal to ask on. Pass {flag} <value>.")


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


def check_in_place(root: Path) -> None:
    dirty = git(root, "status", "--porcelain", "--untracked-files=normal").rstrip("\n")
    if dirty:
        raise InitError(f"{root}: the working tree is not clean:\n{dirty}\nCommit, stash or remove these changes, then run init again.")


def write_in_place(root: Path, files: Mapping[str, tuple[bytes, int]]) -> None:
    """Replace the tracked template checkout with files."""
    git(root, "rm", "-r", "-q", "--", ".")  # every tracked path, so no write follows a tracked symlink; ignored files stay
    for relative, (data, mode) in files.items():
        write_file(root / relative, data, mode)


VISIBILITY = ("public", "private")
COMMIT_MESSAGE = "feat: initial application"
REQUIRED = "`main` now requires the project's checks to pass before a merge, and repository admins can bypass that."


def checks_command(owner: str, repo: str) -> list[str]:
    """The gh command, run in the application, that posts its ruleset requiring the project's checks on the default branch."""
    return ["gh", "api", f"repos/{owner}/{repo}/rulesets", "--input", ".github/required-checks.json"]


def attempt(cwd: Path, command: Sequence[str]) -> tuple[str | None, str]:
    """Run one gh or git step in cwd with stdin closed; return why it failed (None if it did not) and what it printed."""
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True)
    except FileNotFoundError:
        return f"{command[0]} is not installed", ""
    except OSError as error:
        return str(error), ""
    if result.returncode == 0:
        return None, result.stdout.decode(errors="replace")
    said = (result.stderr if result.stderr.strip() else result.stdout).decode(errors="replace").strip()
    return said or f"{command[0]} exited with status {result.returncode}", result.stdout.decode(errors="replace")


def run_steps(cwd: Path, steps: Sequence[Sequence[str]], *later: str) -> list[str] | None:
    """Run steps in cwd in order and return what each printed; at the first failure say which and why, print it, the steps after it and later, and return None."""
    outputs = []
    for index, command in enumerate(steps):
        reason, output = attempt(cwd, command)
        if reason is not None:
            print(f"`{shlex.join(command)}` failed ({reason}); to finish, run these in {cwd}, in order:", *map(shlex.join, steps[index:]), *later, sep="\n")
            return None
        outputs.append(output)
    return outputs


def publish_in_place(root: Path, owner: str, repo: str, written: Iterable[str]) -> None:
    """Require the checks, close the template's Dependabot pull requests, then commit and push exactly what init changed; a failure stops only the steps that depend on it."""
    full = f"{owner}/{repo}"
    listing = ["gh", "pr", "list", "--repo", full, "--author", "app/dependabot", "--state", "open", "--json", "number", "--jq", ".[].number"]
    if run_steps(root, [checks_command(owner, repo)]) is not None:
        print(REQUIRED)
    # before the push, which puts the application's dependabot.yml on the branch, so every open Dependabot pull request is the template's
    listed = run_steps(root, [listing], f"gh pr close <number> --repo {full}  # each number it printed")
    closed = [number for number in (listed[0].split() if listed else []) if run_steps(root, [["gh", "pr", "close", number, "--repo", full]]) is not None]
    if closed:
        print(f"Closed the template's Dependabot pull requests {', '.join(f'#{number}' for number in closed)}.")
    written = sorted(written)
    # by path, so the commit holds exactly what init changed; --force keeps a written file that the user's own excludes ignore
    stage = [["git", "add", "-u"], ["git", "--literal-pathspecs", "add", "--force", "--", *written]]
    if run_steps(root, [*stage, ["git", "commit", "-m", COMMIT_MESSAGE], ["git", "push", "-u", "origin", "HEAD"]]) is not None:
        print("Committed the initialization and pushed it to origin.")


def from_template(root: Path, repo: str | None, visibility: str | None) -> Path:
    """Create the person's repository from the template on GitHub, clone it next to root and return the clone."""
    if repo is None:
        repo = ask("repo: ", "--repo")
    while visibility not in VISIBILITY:
        visibility = ask("Visibility [public/private]: ", "--visibility")
    reason, login = attempt(root, ["gh", "api", "user", "--jq", ".login"])
    owner = login.strip()
    if not owner:
        raise InitError(f"gh is not signed in ({reason or 'it named no account'}). Run `gh auth login`, then run init again.")
    derive(owner, repo)
    dest = root.parent / repo
    if os.path.lexists(dest):
        raise InitError(f"{dest}: already exists. Remove it or choose a different --repo.")
    create = ["gh", "repo", "create", f"{owner}/{repo}", "--template", "/".join(TEMPLATE_IDENTITY), f"--{visibility}", "--clone"]
    reason, output = attempt(root.parent, create)
    if reason is not None:
        # gh prints the repository's URL once it is created, so a failure after that is the clone's
        first = f"git clone https://github.com/{owner}/{repo}.git" if output.strip() else shlex.join(create)
        raise InitError(f"`{shlex.join(create)}` failed ({reason}); to finish, run these in {root.parent}, in order:\n{first}\ncd {shlex.quote(repo)}\ntask init")
    return dest


def _run(argv: Sequence[str] | None, root: Path) -> None:
    parser = argparse.ArgumentParser(prog="task init --", description="Create an application from template/.")
    parser.add_argument("--repo", help="the GitHub repository to create (from a clone of the template)")
    parser.add_argument("--visibility", choices=VISIBILITY, help="the new repository's visibility (from a clone of the template)")
    args = parser.parse_args(argv)
    owner, repo = parse_origin(read_origin(root))
    if (owner.lower(), repo.lower()) == TEMPLATE_IDENTITY:
        root = from_template(root, args.repo, args.visibility)
        owner, repo = parse_origin(read_origin(root))
    elif args.repo is not None and args.repo.lower() != repo.lower():
        raise InitError(f"--repo: {args.repo!r} differs from origin's {repo!r}, and an in-place initialization takes it from origin. Drop --repo, or change origin with `git remote set-url origin <url>`.")
    check_in_place(root)
    advice = "An in-place initialization takes the owner and repository from origin, so rename or transfer the repository on GitHub, or point origin at another repository with `git remote set-url origin <url>`, then run init again."
    ids = derive(owner, repo, "origin's owner", "origin's repository", advice)
    files = render(root, ids)
    write_in_place(root, files)
    print(f"Initialized {root} in place as {ids.image}.")  # before gh, which may wait on the network
    publish_in_place(root, owner, repo, files)


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    try:
        _run(argv, Path.cwd() if root is None else root)
    except (InitError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
