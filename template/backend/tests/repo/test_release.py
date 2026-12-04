from pathlib import Path

GITHUB = Path(__file__).resolve().parents[3] / ".github"


def test_publish_tags_the_one_digest_that_build_exposes():
    release = (GITHUB / "workflows/release.yml").read_text(encoding="utf-8")
    publish = (GITHUB / "actions/publish/action.yml").read_text(encoding="utf-8")
    assert "matrix" not in release
    assert "\n      digest: ${{ steps.push.outputs.digest }}\n" in release
    assert (
        "CHECK_IMAGE: ${{ steps.push.outputs.image }}@${{ steps.push.outputs.digest }}"
        in release
    )
    assert "\n    needs: build\n" in release
    assert "\n          digest: ${{ needs.build.outputs.digest }}\n" in release
    assert '--tag "$IMAGE:latest" "$IMAGE@$DIGEST"' in publish
