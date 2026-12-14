"""Turn a checkout of this template into a new React + FastAPI application, in place (standard library only)."""

import argparse
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

IMAGE_SENTINEL = "ghcr.io/trackness/spa-react-python"
NAME_SENTINEL = "SPA React Python"
SLUG_SENTINEL = "spa-react-python"

# What init deletes; every other tracked file is the application's.
TEMPLATE_ONLY = ("initializer/", "LICENSE")
# A line holding only a comment prefix and a template marker; prose that mentions the syntax never matches.
MARKER = re.compile(r"\s*(?:#|<!--) (>>>|<<<) template(?: -->)?\s*")

# GitHub path-segment shape for owner and repo.
SEGMENT = r"[A-Za-z0-9._-]+"
OCI_COMPONENT = r"[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*"
SLUG = r"[a-z0-9]+(-[a-z0-9]+)*"
MAX_LENGTH = 64

GITHUB_HOSTS = ("github.com", "ssh.github.com")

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
    return re.sub(r"""(?<=://)[^/]*@|[^\s/:@'"]*:[^\s/]*@""", "***@", url)


def _origin_error(url: str) -> InitError:
    return InitError(
        f"origin: cannot determine a GitHub owner and repository from {redact(url)!r}. "
        "Set origin to one of https://github.com/<owner>/<repo>, git@github.com:<owner>/<repo>, "
        "ssh://git@github.com/<owner>/<repo> or ssh://git@ssh.github.com:443/<owner>/<repo>, "
        "for example with `git remote set-url origin <url>`. An SSH host alias for github.com also works."
    )


def resolve_host(host: str) -> str:
    """The host name `ssh -G` reports for an SSH host alias, or host itself when ssh cannot say."""
    reason, output = attempt(Path.cwd(), ["ssh", "-G", host])
    if reason is None:
        for line in output.splitlines():
            if line.startswith("hostname "):
                return line.removeprefix("hostname ").strip()
    return host


def parse_origin(url: str) -> tuple[str, str]:
    """Return the (owner, repo) of a GitHub origin URL, in origin's case; an SSH host alias counts when ssh resolves it to GitHub."""
    ssh_user = r"(?:[^@/:]+@)?"
    # starts with a letter or digit, so ssh never reads it as an option
    host = r"([A-Za-z0-9][\w.-]*)"
    path = rf"({SEGMENT})/({SEGMENT})/?"
    if match := re.fullmatch(rf"https://(?:[^@/]+@)?(?i:github\.com)/{path}", url):
        owner, repo = match.groups()
    elif match := re.fullmatch(rf"ssh://{ssh_user}{host}(?::\d+)?/{path}", url) or re.fullmatch(rf"{ssh_user}{host}:{path}", url):
        name, owner, repo = match.groups()
        if name.lower() not in GITHUB_HOSTS and resolve_host(name).lower() not in GITHUB_HOSTS:
            raise _origin_error(url)
    else:
        raise _origin_error(url)
    repo = repo.removesuffix(".git")
    if not repo:
        raise _origin_error(url)
    return owner, repo


def git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return stdout."""
    command = ["git", *args]
    reason, output = attempt(cwd, command)
    if reason is not None:
        raise InitError(f"`{' '.join(command)}` failed in {cwd}: {reason}. Fix the cause git reports and run the command again.")
    return output


def strip_blocks(text: str, path: str) -> str:
    """Remove every template block, its marker lines included; an unpaired or nested marker is an error naming path and its line."""
    kept: list[str] = []
    opened: int | None = None
    lines = re.split(r"(?<=\n)", text)
    for number, line in enumerate(lines, 1):
        marker = MARKER.fullmatch(line)
        if marker and marker[1] == ">>>":
            if opened is not None:
                raise InitError(f"{path}:{number}: '>>> template' inside the block opened on line {opened}; blocks do not nest. Close that block first, then run init again.")
            opened = number
        elif marker:
            if opened is None:
                raise InitError(f"{path}:{number}: '<<< template' closes no block. Remove it or open its block with '>>> template', then run init again.")
            opened = None
        elif opened is None:
            kept.append(line)
    if opened is not None:
        raise InitError(f"{path}:{opened}: '>>> template' is never closed. Close it with '<<< template', then run init again.")
    return "".join(kept)


def rename(text: str, ids: Identifiers) -> str:
    """Give text the application's identity: the image, the name and the slug, the image matched first and the slug not inside the template's own trackness/spa-react-python."""
    # one pass, so a new identity that contains a sentinel is never replaced again
    new = {IMAGE_SENTINEL: ids.image, NAME_SENTINEL: ids.name, SLUG_SENTINEL: ids.slug}
    pattern = rf"{re.escape(IMAGE_SENTINEL)}|{re.escape(NAME_SENTINEL)}|(?<!trackness/){re.escape(SLUG_SENTINEL)}"
    return re.sub(pattern, lambda match: new[match[0]], text)


def template_only(path: str) -> bool:
    return any(path.startswith(entry) if entry.endswith("/") else path == entry for entry in TEMPLATE_ONLY)


def transform(root: Path, ids: Identifiers) -> dict[str, bytes]:
    """The new bytes of every tracked regular text file outside TEMPLATE_ONLY that init changes; reads only, so an error leaves root as it was."""
    changes: dict[str, bytes] = {}
    for path in filter(None, git(root, "ls-files", "-z").split("\0")):
        file = root / path
        if template_only(path) or file.is_symlink() or not file.is_file():
            continue
        data = file.read_bytes()
        try:
            text = data.decode()
        except UnicodeDecodeError:
            continue
        new = rename(strip_blocks(text, path), ids).encode()
        if new != data:
            changes[path] = new
    return changes


def ask(prompt: str, flag: str) -> str:
    if sys.stdin.isatty():
        try:
            return input(prompt)
        except EOFError:
            pass
    raise InitError(f"{flag}: no value given and no terminal to ask on. Pass {flag} <value>.")


VISIBILITY = ("public", "private")


def attempt(cwd: Path, command: Sequence[str]) -> tuple[str | None, str]:
    """Run one gh or git step in cwd with stdin closed; return why it failed, credentials in URLs masked (None if it did not) and what it printed."""
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True)
    except FileNotFoundError:
        return f"{command[0]} is not installed", ""
    except OSError as error:
        return str(error), ""
    if result.returncode == 0:
        return None, result.stdout.decode(errors="replace")
    said = (result.stderr if result.stderr.strip() else result.stdout).decode(errors="replace").strip()
    return redact(said or f"{command[0]} exited with status {result.returncode}"), result.stdout.decode(errors="replace")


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


def publish_in_place(root: Path, owner: str, repo: str) -> None:
    """Require the checks and the lockfile, turn on Dependabot alerts and security updates, close the Dependabot pull requests for initializer/, then commit and push what init changed; a failure stops only the steps that depend on it."""
    full = f"{owner}/{repo}"
    initializer_prs = '.[] | select(any(.files[].path; startswith("initializer/"))) | .number'
    listing = ["gh", "pr", "list", "--repo", full, "--author", "app/dependabot", "--state", "open", "--json", "number,files", "--jq", initializer_prs]
    # posts the ruleset requiring the project's checks on the default branch
    if run_steps(root, [["gh", "api", f"repos/{full}/rulesets", "--input", ".github/required-checks.json"]]) is not None:
        print("The default branch now requires the project's checks to pass before a merge, and repository admins can bypass that.")
    if run_steps(root, [["gh", "api", f"repos/{full}/actions/policies", "--input", ".github/lockfile-policy.json"]]) is not None:
        print("Workflows now run only with their actions locked in .github/workflows/actions.lock.")
    # its own step, so a refused ruleset (a private repository on GitHub Free) does not skip it; security updates once read off right after the PUT, so confirm them
    turn_on = ["gh", "api", "-X", "PUT", f"repos/{full}/automated-security-fixes"]
    enabled = run_steps(root, [["gh", "api", "-X", "PUT", f"repos/{full}/vulnerability-alerts"], turn_on, ["gh", "api", f"repos/{full}/automated-security-fixes", "--jq", ".enabled"]])
    if enabled is not None:
        print("Dependabot alerts and security updates are on." if enabled[2].strip() == "true" else f"Dependabot security updates still read as off; turn them on with `{shlex.join(turn_on)}`.")
    # their directory is gone after init; every other Dependabot pull request is a real update for the application, and Dependabot rebases it
    listed = run_steps(root, [listing], f"gh pr close <number> --repo {full}  # each number it printed")
    closed = [number for number in (listed[0].split() if listed else []) if run_steps(root, [["gh", "pr", "close", number, "--repo", full]]) is not None]
    if closed:
        print(f"Closed the Dependabot pull requests for initializer/ {', '.join(f'#{number}' for number in closed)}.")
    # the tree was clean before init, so everything it stages is what init changed
    if run_steps(root, [["git", "add", "-A"], ["git", "commit", "-m", "feat: initial application"], ["git", "push", "-u", "origin", "HEAD"]]) is not None:
        print("Committed the initialization and pushed it to origin.")


def from_template(root: Path, repo: str | None, visibility: str | None) -> Path:
    """Create the person's repository from the template on GitHub, clone it next to root and return the clone."""
    if repo is None:
        repo = ask("repo: ", "--repo")
    while visibility not in VISIBILITY:
        visibility = ask("Visibility [public/private]: ", "--visibility")
    reason, login = attempt(root, ["gh", "api", "user", "--jq", ".login"])
    owner = login.strip()
    if reason == "gh is not installed":
        raise InitError("gh is not installed. Install it from https://cli.github.com, run `gh auth login`, then run init again.")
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
    parser = argparse.ArgumentParser(prog="task init --", description="Turn this checkout into a new application.")
    parser.add_argument("--repo", help="the GitHub repository to create (from a clone of the template)")
    parser.add_argument("--visibility", choices=VISIBILITY, help="the new repository's visibility (from a clone of the template)")
    args = parser.parse_args(argv)
    owner, repo = parse_origin(git(root, "remote", "get-url", "origin").strip())
    if (owner.lower(), repo.lower()) == TEMPLATE_IDENTITY:
        root = from_template(root, args.repo, args.visibility)
        owner, repo = parse_origin(git(root, "remote", "get-url", "origin").strip())
    elif args.repo is not None or args.visibility is not None:
        raise InitError("--repo and --visibility apply only when init runs in a clone of the template; this clone's repository comes from origin. Drop them.")
    dirty = git(root, "status", "--porcelain", "--untracked-files=normal").rstrip("\n")
    if dirty:
        raise InitError(f"{root}: the working tree is not clean:\n{dirty}\nCommit, stash or remove these changes, then run init again.")
    advice = "An in-place initialization takes the owner and repository from origin, so rename or transfer the repository on GitHub, or point origin at another repository with `git remote set-url origin <url>`, then run init again."
    ids = derive(owner, repo, "origin's owner", "origin's repository", advice)
    changes = transform(root, ids)  # every refusal happens before this returns, so a refused init changes nothing
    git(root, "rm", "-r", "-q", "--", *TEMPLATE_ONLY)
    for relative, data in changes.items():  # the only place an application file is written; write_bytes keeps its mode
        (root / relative).write_bytes(data)
    print(f"Initialized {root} in place as {ids.image}.")  # before gh, which may wait on the network
    publish_in_place(root, owner, repo)


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    try:
        _run(argv, Path.cwd() if root is None else root)
    except (InitError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
