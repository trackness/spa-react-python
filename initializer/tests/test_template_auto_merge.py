"""The template repository merges Dependabot's eligible updates to itself, with the same action a generated project uses."""

from support import REPO_ROOT

OWN = (REPO_ROOT / ".github/actions/auto-merge/action.yml").read_text(encoding="utf-8")
GENERATED = (REPO_ROOT / "template/.github/actions/auto-merge/action.yml").read_text(encoding="utf-8")


def test_the_template_s_action_is_the_generated_project_s_apart_from_its_own_paths_and_merge_method() -> None:
    assert "python3 template/.github/scripts/dependabot_eligible.py" in OWN
    assert 'gh pr merge "$PR_URL" --squash --match-head-commit "$HEAD_SHA"' in OWN  # this repository allows squash merges only
    assert 'gh workflow run template-ci.yml --ref "$GITHUB_BASE_REF"' in OWN
    steps = lambda text: [line for line in text.split("runs:\n", 1)[1].splitlines() if not line.lstrip().startswith("#")]
    same = OWN.replace("template/.github/scripts/", ".github/scripts/").replace("--squash", "--merge").replace("template-ci.yml", "release.yml")
    assert steps(same) == steps(GENERATED)
