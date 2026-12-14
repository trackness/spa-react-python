import pytest

from init_project import Identifiers, InitError, derive
from support import EXAMPLE_IMAGE, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG


def test_derive_computes_slug_and_image():
    assert derive(EXAMPLE_OWNER, EXAMPLE_REPO) == Identifiers(EXAMPLE_REPO, EXAMPLE_SLUG, EXAMPLE_IMAGE)


@pytest.mark.parametrize("repo", ["my__app", "my--app", "My_App"])
def test_derive_normalizes_the_slug_as_python_does(repo):
    assert derive("o", repo) == Identifiers(repo, "my-app", f"ghcr.io/o/{repo.lower()}")


@pytest.mark.parametrize("owner", ["", "bad owner", "a/b", "-lead", "a..b"])
def test_derive_rejects_owner(owner):
    with pytest.raises(InitError, match="^owner: "):
        derive(owner, EXAMPLE_REPO)


@pytest.mark.parametrize("repo", ["", "x/y", "a..b"])
def test_derive_rejects_repo(repo):
    with pytest.raises(InitError, match="--repo"):
        derive(EXAMPLE_OWNER, repo)


@pytest.mark.parametrize(("owner", "rule", "other"), [("bad owner", "only letters", "start and end"), ("a..b", "start and end", "only letters")])
def test_segment_error_names_only_the_rule_that_failed(owner, rule, other):
    with pytest.raises(InitError) as error:
        derive(owner, EXAMPLE_REPO)
    assert rule in str(error.value) and other not in str(error.value)

