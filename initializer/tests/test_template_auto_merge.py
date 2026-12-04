"""The template repository merges Dependabot's eligible updates to itself, with the same action a generated project uses."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/template-ci.yml").read_text(encoding="utf-8")
OWN = (ROOT / ".github/actions/auto-merge/action.yml").read_text(encoding="utf-8")
GENERATED = (ROOT / "template/.github/actions/auto-merge/action.yml").read_text(encoding="utf-8")


def test_auto_merge_runs_only_for_dependabot_in_the_template_after_every_check() -> None:
    job = WORKFLOW.split("\n  auto-merge:\n", 1)[1]
    assert "    if: github.event.repository.is_template && github.event.pull_request.user.login == 'dependabot[bot]'\n" in job
    assert "    needs: [initializer, baseline, image]\n" in job
    assert "      contents: write\n      pull-requests: write\n      actions: write\n" in job
    assert "      - uses: $/.github/actions/auto-merge\n" in job
    assert "\n  workflow_dispatch:" in WORKFLOW  # the job starts this workflow on the base branch after its merge


def test_the_template_s_action_is_the_generated_project_s_apart_from_its_own_paths_and_merge_method() -> None:
    assert "python3 template/.github/scripts/dependabot_eligible.py" in OWN
    assert 'gh pr merge "$PR_URL" --squash --match-head-commit "$HEAD_SHA"' in OWN  # this repository allows squash merges only
    assert 'gh workflow run template-ci.yml --ref "$GITHUB_BASE_REF"' in OWN
    steps = lambda text: [line for line in text.split("runs:\n", 1)[1].splitlines() if not line.lstrip().startswith("#")]
    same = OWN.replace("template/.github/scripts/", ".github/scripts/").replace("--squash", "--merge").replace("template-ci.yml", "release.yml")
    assert steps(same) == steps(GENERATED)
