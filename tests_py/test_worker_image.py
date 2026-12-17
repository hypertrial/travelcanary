import os
import subprocess
from pathlib import Path


def test_signed_worker_refuses_bad_credentials_and_provenance(tmp_path):
    revision = "b" * 40
    env = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "GITHUB_SHA": revision,
        "APPROVED_SHA": revision,
        "GITHUB_REPOSITORY": "hypertrial/travelcanary",
        "WORKER_DIGEST": "sha256:" + "a" * 64,
        "WORKER_TAG": "v1.2.3",
        "PROOF": revision,
        "TRACE": str(tmp_path / "calls"),
    }
    for name, body in {
        "git": 'echo "$GITHUB_SHA"',
        "cosign": 'exit "${INVALID:-0}"',
        "docker": """
echo "$1" >> "$TRACE"
case "$1" in
  buildx) printf '{"linux/amd64":{"SLSA":{"invocation":{"parameters":{"args":{"build-arg:TRAVELCANARY_REVISION":"%s","build-arg:TRAVELCANARY_REPOSITORY":"hypertrial/travelcanary"}}}}}}' "$PROOF";;
  image) printf '[{"Config":{"Env":["TRAVELCANARY_REVISION=%s"]}}]' "$GITHUB_SHA";;
esac
""",
    }.items():
        f = tmp_path / name
        f.write_text("#!/bin/sh\n" + body + "\n")
        f.chmod(0o700)

    def check(**changes):
        Path(env["TRACE"]).write_text("")
        ok = subprocess.run(["bash", "scripts/resolve-worker.sh"], env={**env, **changes}).returncode == 0
        return ok, Path(env["TRACE"]).read_text().splitlines()

    assert check(INVALID="1") == (False, [])
    assert check(WORKER_TAG="") == (False, [])
    assert check(PROOF="stale") == (False, ["buildx"])
    assert check() == (True, ["buildx", "pull", "image", "tag"])
    assert check(WORKER_DIGEST="", WORKER_TAG="") == (True, ["build"])
