"""Turn template/ into a new React + FastAPI application (standard library only)."""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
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


def _reject_sentinel(flag: str, value: str, found: str | None = None, advice: str | None = None) -> None:
    if SENTINEL_TEXT.search(value.encode()):
        shown = repr(value) if found is None else f"{found!r} (derived slug {value!r})"
        raise InitError(f"{flag}: {shown} contains 'spa-template' or 'SPA Template', which the template reserves for its own identity. {advice or 'Choose a different value.'}")


def _check_name(name: str) -> None:
    if len(name) > MAX_LENGTH or name.endswith(" ") or not re.fullmatch(r"\w[\w .-]*", name):
        raise InitError(f"--name: {name!r} must be 1-{MAX_LENGTH} characters: letters, digits, spaces, '.', '_' or '-', starting with a letter, digit or underscore and not ending with a space. Pass a name that follows this rule.")
    _reject_sentinel("--name", name)


def _check_segment(flag: str, value: str, advice: str | None = None) -> None:
    if not re.fullmatch(SEGMENT, value):
        raise InitError(f"{flag}: {value!r} must be non-empty and use only letters, digits, '.', '_' and '-'. {advice or 'Pass a value that follows this rule.'}")
    if not re.fullmatch(OCI_COMPONENT, value.lower()):
        raise InitError(f"{flag}: {value!r} must start and end with a letter or digit, and separate them only with '.', '_', '__' or one or more '-'. {advice or 'Pass a value that follows this rule.'}")
    _reject_sentinel(flag, value, advice=advice)


def _derive_slug(flag: str, repo: str, advice: str | None = None) -> str:
    slug = repo.lower().replace(".", "-").replace("_", "-")
    if len(slug) > MAX_LENGTH or not re.fullmatch(SLUG, slug):
        raise InitError(f"{flag}: {repo!r} gives the slug {slug!r}, which must be at most {MAX_LENGTH} characters of lowercase letters and digits joined by single '-'. {advice or 'Choose a repository name that derives a valid slug.'}")
    _reject_sentinel(flag, slug, found=repo, advice=advice)
    return slug


def derive(name: str, owner: str, repo: str) -> Identifiers:
    _check_name(name)
    _check_segment("--owner", owner)
    _check_segment("--repo", repo)
    return Identifiers(name, _derive_slug("--repo", repo), f"ghcr.io/{owner.lower()}/{repo.lower()}")


def redact(url: str) -> str:
    return re.sub(r"(?<=://)[^/]*@", "***@", url)


def ssh_hostname(host: str) -> str:
    """The hostname `ssh -G` resolves for host, so ~/.ssh/config aliases of GitHub are recognised."""
    try:
        result = subprocess.run(["ssh", "-G", host], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=10)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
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
    if match := re.fullmatch(rf"https://(?i:github\.com)/{path}", url):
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


def names_github_directly(url: str) -> bool:
    """Whether an origin parse_origin accepted names github.com or ssh.github.com itself, not a ~/.ssh/config alias of it."""
    match = re.match(r"(?:https://|ssh://)?(?:[^@/:]+@)?([^/:]+)", url)
    return match is not None and match[1].lower() in GITHUB_SSH_HOSTS


def git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return stdout; --no-optional-locks keeps read-only calls from rewriting the index."""
    command = ["git", "--no-optional-locks", *args]
    result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode != 0:
        raise InitError(f"`{' '.join(command)}` failed in {cwd}: {result.stderr.decode(errors='replace').strip()}. Fix the cause git reports and run the command again.")
    return os.fsdecode(result.stdout)  # bytes mode keeps a \r inside a -z file name; fsdecode round-trips a non-UTF-8 one


def file_mode(st_mode: int) -> int:
    """The one mode rule for application files: executable if any execute bit is set."""
    return 0o755 if st_mode & 0o111 else 0o644


def render(root: Path, ids: Identifiers) -> dict[str, tuple[bytes, int]]:
    """Map each application-relative POSIX path to its substituted bytes and mode, from root's template/ working tree."""
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--deduplicate", "--", "template/").split("\0")
    files: dict[str, tuple[bytes, int]] = {}
    sources: dict[str, str] = {}
    for source in filter(None, listed):
        if (root / source).is_symlink():
            raise InitError(f"{source}: is a symbolic link, and init copies only regular files from template/. Replace it with a regular file that holds the content the application needs.")
        if not (root / source).is_file():
            continue
        target = source.removeprefix("template/")
        if target == "AGENTS.md.tmpl":
            target = "AGENTS.md"
        if SENTINEL_TEXT.search(os.fsencode(target)):
            raise InitError(f"{target}: this output path contains 'spa-template' or 'SPA Template'. Rename the file or directory under template/ so its path does not.")
        if target in sources:
            raise InitError(f"{target}: {sources[target]} and {source} both map to this output path. Remove one of them.")
        sources[target] = source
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
        try:
            shutil.rmtree(dest)
        except BaseException as error:  # the cleanup error must not replace the original one
            print(f"Could not remove {dest}: {str(error) or type(error).__name__}. Remove it by hand.", file=sys.stderr)
        raise


# printed for the user when the automatic rollback fails; the automatic rollback runs only the restore
ROLLBACK_COMMANDS = (("restore", "--source=HEAD", "--staged", "--worktree", "--", "."), ("clean", "-fd"))


def check_in_place(root: Path) -> None:
    if not (root / "template").is_dir():
        raise InitError(f"{root}: has no template/ directory, so it is already initialized. Run init in a fresh checkout of the template.")
    dirty = git(root, "status", "--porcelain", "--untracked-files=normal").rstrip("\n")
    if dirty:
        raise InitError(f"{root}: the working tree is not clean:\n{dirty}\nCommit, stash or remove these changes, then run init again.")


def write_in_place(root: Path, files: Mapping[str, tuple[bytes, int]]) -> None:
    """Replace the tracked template checkout with files; on any failure restore it from HEAD."""
    tracked = set(git(root, "ls-files", "-z").split("\0")) - {""}
    for relative in tracked:
        if (root / relative).is_dir(follow_symlinks=False):
            raise InitError(f"{relative}: is a submodule, and in-place initialization does not support submodules. Remove it with `git rm {relative}`, commit, then run init again.")
    for relative in files:
        if blocker := next((parent for parent in reversed((root / relative).parents) if root in parent.parents and os.path.lexists(parent) and not parent.is_dir(follow_symlinks=False)), None):
            raise InitError(f"{relative}: {blocker.relative_to(root)} on this path is a file or a symbolic link where the application needs a directory, and init neither writes through nor replaces it. Move or delete it, then run init again.")
        if (root / relative).is_dir(follow_symlinks=False):
            raise InitError(f"{relative}: a directory sits where the application needs this file. Move or delete it, and commit if it holds tracked files, then run init again.")
        if relative not in tracked and os.path.lexists(root / relative):
            raise InitError(f"{relative}: an untracked or ignored local file is where the application needs this file. Move or delete it, then run init again.")
    new = files.keys() - tracked
    # the directories this run will create, so a rollback removes exactly those and nothing a user already had
    created = {parent for relative in new for parent in (root / relative).parents if root in parent.parents and not os.path.lexists(parent)}
    try:
        for relative in tracked:  # rendered paths too, so no write follows a tracked symlink
            (root / relative).unlink()
        for relative, (data, mode) in files.items():
            write_file(root / relative, data, mode)
        parents = {parent for relative in tracked - files.keys() for parent in (root / relative).parents if parent != root and root in parent.parents}
        for parent in sorted(parents, key=lambda p: len(p.parts), reverse=True):
            if parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
    except BaseException:
        failures: list[str] = []
        leftover = ""
        try:
            try:
                for relative in new:  # validation found nothing here, so the run wrote it
                    _attempt(failures, (root / relative).unlink, missing_ok=True)
                for directory in sorted(created, key=lambda p: len(p.parts), reverse=True):
                    if os.path.lexists(directory):  # rmdir only: a directory holding anything else stays
                        _attempt(failures, directory.rmdir)
            finally:  # the restore alone, since git clean -fd would also delete a user's empty untracked directory
                _attempt(failures, git, root, *ROLLBACK_COMMANDS[0])
            leftover = git(root, "status", "--porcelain", "--untracked-files=normal").rstrip("\n")
        except BaseException as error:  # anything between the steps, even a second Ctrl-C, is reported, not raised
            failures.append(str(error) or type(error).__name__)
        if leftover:
            failures.append(f"the checkout still differs from HEAD:\n{leftover}")
        if failures:
            deleted = "the untracked entries listed above (marked ??) and any empty untracked directory" if leftover else "every untracked file and directory"
            print(
                "The rollback failed:", *failures,
                f"`git clean -fd` deletes {deleted}, so move any you want to keep first. Restore the checkout with:",
                *(f"git {' '.join(command)}" for command in ROLLBACK_COMMANDS), sep="\n", file=sys.stderr,
            )
        else:
            print("The write failed; the checkout was restored to HEAD.", file=sys.stderr)
        raise


def _attempt[T](failures: list[str], step: Callable[..., T], *args: object, **kwargs: object) -> T | None:
    """Run one rollback step, recording its error instead of raising it, so the later steps still run."""
    try:
        return step(*args, **kwargs)
    except BaseException as error:  # even a second Ctrl-C must not skip the restore or hide the recovery commands
        failures.append(str(error) or type(error).__name__)
        return None


GH_TIMEOUT = 30  # seconds: a stalled network must not keep a finished initialization waiting
PUSH_TIMEOUT = 120  # seconds: the first push carries the whole application
GITHUB = ("public", "private", "no")
COMMIT_MESSAGE = "feat: initial application"
REQUIRED = "`main` now requires the project's checks to pass before a merge, and repository admins can bypass that."


def checks_command(owner: str, repo: str) -> list[str]:
    """The gh command, run in the application, that posts its ruleset requiring the project's checks on the default branch."""
    return ["gh", "api", f"repos/{owner}/{repo}/rulesets", "--input", ".github/required-checks.json"]


def attempt(cwd: Path, command: Sequence[str]) -> tuple[str | None, str]:
    """Run one gh or git step in cwd, bounded and with stdin closed; return why it failed (None if it did not) and what it printed."""
    timeout = PUSH_TIMEOUT if tuple(command[:2]) == ("git", "push") else GH_TIMEOUT
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except FileNotFoundError:
        return f"{command[0]} is not installed", ""
    except OSError as error:
        return str(error), ""
    except subprocess.TimeoutExpired:
        return f"{command[0]} did not answer within {timeout} seconds", ""
    if result.returncode == 0:
        return None, result.stdout.decode(errors="replace")
    said = [line for line in (result.stderr if result.stderr.strip() else result.stdout).decode(errors="replace").splitlines() if line.strip()]
    # git's own reason, not the "To <url>" line a rejected push starts with
    reason = next((line for line in said if line.startswith(("fatal:", "error:", " ! "))), said[0] if said else f"{command[0]} exited with status {result.returncode}")
    return reason.strip(), ""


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


def publish_in_place(root: Path, origin: str, owner: str, repo: str, written: Iterable[str]) -> None:
    """Require the checks, record Dependabot's open pull requests, commit and push exactly what init changed, then close those pull requests; a failure stops only the steps that depend on it."""
    full = f"{owner}/{repo}"
    # once the push puts the application's dependabot.yml on the default branch, Dependabot opens its own pull requests, so a list run later must stop before it
    before = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    listing = ["gh", "pr", "list", "--repo", full, "--author", "app/dependabot", "--state", "open", "--json", "number", "--jq", ".[].number", "--search", f"created:<{before}"]
    close = f"gh pr close <number> --repo {full}"
    branch = attempt(root, ["git", "branch", "--show-current"])[1].strip()
    on_default = attempt(root, ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"])[1].strip() == f"origin/{branch}"
    numbers: list[str] = []
    if not names_github_directly(origin):  # gh acts as its own signed-in account, which need not be the one behind the alias's key
        print(f"origin's host is an SSH alias, so GitHub was not asked to require the project's checks; to require them, run `{shlex.join(checks_command(owner, repo))}` with gh signed in as the account that owns the repository.")
        print(f"With that account, once this commit is on the default branch, close the template's Dependabot pull requests: `{shlex.join(listing)}` lists them, as only those opened before this push are the template's, and `{close}` closes each.")
    else:
        if run_steps(root, [checks_command(owner, repo)]) is not None:
            print(REQUIRED)
        if (listed := run_steps(root, [listing], f"{close}  # each number it printed, once this commit is on the default branch; only those opened before this push are the template's")) is not None:
            numbers = listed[0].split()
    written = sorted(written)
    # check_in_place allowed only ignored local files, but one ignored only by template/.gitignore, which the write removed, is no longer ignored; say it stays out
    if stray := sorted(set(attempt(root, ["git", "ls-files", "-z", "--others", "--exclude-standard"])[1].split("\0")) - {"", *written}):
        print(f"The commit leaves out {', '.join(stray)}, which init did not write.")
    closes = [["gh", "pr", "close", number, "--repo", full] for number in numbers]
    # by path, so the commit holds exactly what init changed; --force keeps a written file that the user's own excludes ignore
    stage = [["git", "add", "-u"], ["git", "--literal-pathspecs", "add", "--force", "--", *written]]
    after_merge = "" if on_default else f"  # once {branch} is merged into the default branch"
    if run_steps(root, [*stage, ["git", "commit", "-m", COMMIT_MESSAGE], ["git", "push", "-u", "origin", "HEAD"]], *(shlex.join(command) + after_merge for command in closes)) is None:
        return
    closed = [number for number, command in zip(numbers, closes) if on_default and run_steps(root, [command]) is not None]
    print(f"Committed the initialization and pushed it to origin's {branch}" + (f", and closed the template's Dependabot pull requests {', '.join(f'#{number}' for number in closed)}" if closed else "") + ".")
    if not on_default:
        if closes:
            print(f"`{branch}` is not origin's default branch, so no pull request was closed; what remains is merging it into the default branch, then running:", *map(shlex.join, closes), sep="\n")
        else:
            print(f"`{branch}` is not origin's default branch, so what remains is merging it into the default branch.")


def _run(argv: Sequence[str] | None, root: Path) -> None:
    parser = argparse.ArgumentParser(prog="task init --", description="Create an application from template/.")
    parser.add_argument("--name", help="application name")
    parser.add_argument("--owner", help="GitHub owner (adjacent mode)")
    parser.add_argument("--repo", help="GitHub repository (adjacent mode)")
    parser.add_argument("--github", choices=GITHUB, help="create the repository on GitHub, public or private, or not (adjacent mode)")
    args = parser.parse_args(argv)
    origin = read_origin(root)
    owner, repo = parse_origin(origin)
    if (owner, repo) != TEMPLATE_IDENTITY:
        for flag, given, actual in (("--owner", args.owner, owner), ("--repo", args.repo, repo)):
            if given is not None and given.lower() != actual:
                raise InitError(f"{flag}: {given!r} differs from origin's {actual!r}, and an in-place initialization takes it from origin. Drop {flag}, or change origin with `git remote set-url origin <url>`.")
        if args.github is not None:
            raise InitError("--github: applies only when init creates the repository, from a clone of the template, and origin's repository already exists. Drop --github.")
        check_in_place(root)
        advice = "An in-place initialization takes the owner and repository from origin, so rename or transfer the repository on GitHub, or point origin at another repository with `git remote set-url origin <url>`, then run init again."
        _check_segment("origin's owner", owner, advice)
        _check_segment("origin's repository", repo, advice)
        _derive_slug("origin's repository", repo, advice)
        ids = derive(repo if args.name is None else args.name, owner, repo)
        files = render(root, ids)
        write_in_place(root, files)
        print(f"Initialized {root} in place as {ids.image}.")  # before gh, which may wait on the network
        publish_in_place(root, origin, owner, repo, files)
        return
    name = ask(args.name, "name")
    _check_name(name)  # before it can become the repository name
    owner = args.owner if args.owner is not None else (attempt(root, ["gh", "api", "user", "--jq", ".login"])[1].strip() or ask(None, "owner"))
    repo = args.repo
    if repo is None:
        repo = re.sub(" +", "-", name.lower())
        try:
            _check_segment("--repo", repo)
            _derive_slug("--repo", repo)
        except InitError as error:
            print(f"The name could not be turned into a repository name. {error}", file=sys.stderr)
            repo = ask(None, "repo")
    ids = derive(name, owner, repo)
    dest = root.parent / ids.slug
    if dest.exists() and dest.samefile(root):  # samefile, not ==: on a case-insensitive filesystem My-App is my-app
        raise InitError(f"{root}: this template clone's own directory is named after the application's slug {ids.slug!r}, so the application cannot be created next to it. Clone the template into a directory with another name, or choose a different --repo.")
    if os.path.lexists(dest):
        raise InitError(f"{dest}: already exists. Remove it or choose a different --repo.")
    visibility = args.github
    while visibility not in GITHUB:
        try:
            visibility = input(f"Create github.com/{owner}/{repo}? [public/private/no]: ") if sys.stdin.isatty() else "no"
        except EOFError:
            visibility = "no"
    write_adjacent(dest, render(root, ids))
    print(f"Created {dest}.")
    steps = [
        ["gh", "repo", "create", f"{owner}/{repo}", "--private" if visibility == "no" else f"--{visibility}", "--source", str(dest)],
        ["git", "add", "-A", "-f"],  # -f: the new repository holds only what init wrote, so even a file the person's own excludes match belongs in it
        ["git", "commit", "-m", COMMIT_MESSAGE],
        ["git", "push", "-u", "origin", "main"],
        checks_command(owner, repo),
    ]
    if visibility == "no":
        print(f"To put it on GitHub, run these in {dest}, in order (--public instead of --private makes the repository public):", *map(shlex.join, steps), sep="\n")
    elif run_steps(dest, steps) is not None:
        print(f"Created https://github.com/{owner}/{repo}.", "The first commit is pushed to its main branch.", REQUIRED, sep="\n")


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    try:
        _run(argv, Path.cwd() if root is None else root)
    except (InitError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
