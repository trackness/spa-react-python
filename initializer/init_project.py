"""Turn template/ into a new React + FastAPI application (standard library only)."""

import re
import sys
from dataclasses import dataclass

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


def ask(value: str | None, flag: str) -> str:
    if value is not None:
        return value
    if sys.stdin.isatty():
        try:
            return input(f"{flag}: ")
        except EOFError:
            pass
    raise InitError(f"--{flag}: no value given and no terminal to ask on. Pass --{flag} <value>.")
