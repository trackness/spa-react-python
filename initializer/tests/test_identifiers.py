import pytest

from init_project import Identifiers, InitError, derive
from support import EXAMPLE_IMAGE, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG


def test_derive_computes_slug_and_image():
    assert derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO) == Identifiers(EXAMPLE_NAME, EXAMPLE_SLUG, EXAMPLE_IMAGE)


def test_derive_accepts_maximum_lengths():
    assert derive("N" * 64, "o", "r" * 64) == Identifiers("N" * 64, "r" * 64, "ghcr.io/o/" + "r" * 64)


@pytest.mark.parametrize("owner", ["", "bad owner", "a/b", "-lead", "a..b"])
def test_derive_rejects_owner(owner):
    with pytest.raises(InitError, match="--owner"):
        derive(EXAMPLE_NAME, owner, EXAMPLE_REPO)


@pytest.mark.parametrize("repo", ["", "x/y", "_lead", "a..b", "my__app", "r" * 65])
def test_derive_rejects_repo(repo):
    with pytest.raises(InitError, match="--repo"):
        derive(EXAMPLE_NAME, EXAMPLE_OWNER, repo)


@pytest.mark.parametrize(("owner", "rule", "other"), [("bad owner", "only letters", "start and end"), ("a..b", "start and end", "only letters")])
def test_segment_error_names_only_the_rule_that_failed(owner, rule, other):
    with pytest.raises(InitError) as error:
        derive(EXAMPLE_NAME, owner, EXAMPLE_REPO)
    assert rule in str(error.value) and other not in str(error.value)

