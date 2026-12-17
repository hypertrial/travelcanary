#!/usr/bin/env bash
# Only a reviewed immutable release may receive runtime credentials.
set -euo pipefail
[[ "$GITHUB_SHA" =~ ^[a-f0-9]{40}$ && "$GITHUB_SHA" == "$APPROVED_SHA" ]] || exit 1
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]] || exit 1
if [[ -z "${WORKER_DIGEST:-}" && -z "${WORKER_TAG:-}" ]]; then
  docker build --target runtime --build-arg "TRAVELCANARY_REVISION=$GITHUB_SHA" -t travelcanary-worker .
  exit 0
fi
[[ "$WORKER_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 1
[[ "$WORKER_TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
[[ "$GITHUB_REPOSITORY" == hypertrial/travelcanary ]] || exit 1
image="ghcr.io/$GITHUB_REPOSITORY@$WORKER_DIGEST"
cosign verify --certificate-identity "https://github.com/$GITHUB_REPOSITORY/.github/workflows/release.yml@refs/tags/$WORKER_TAG" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  -a "revision=$GITHUB_SHA" -a "repository=$GITHUB_REPOSITORY" "$image" >/dev/null
# The signed OCI index covers both the platform manifests and BuildKit attestations.
docker buildx imagetools inspect "$image" --format '{{json .Provenance}}' |
  jq -e --arg sha "$GITHUB_SHA" --arg repo "$GITHUB_REPOSITORY" '
    .["linux/amd64"].SLSA |
    ((.invocation.parameters.args["build-arg:TRAVELCANARY_REVISION"] // .buildDefinition.externalParameters.args["build-arg:TRAVELCANARY_REVISION"]) == $sha) and
    ((.invocation.parameters.args["build-arg:TRAVELCANARY_REPOSITORY"] // .buildDefinition.externalParameters.args["build-arg:TRAVELCANARY_REPOSITORY"]) == $repo)
  ' >/dev/null
docker pull --platform linux/amd64 "$image"
docker image inspect "$image" | jq -e --arg rev "TRAVELCANARY_REVISION=$GITHUB_SHA" '.[0].Config.Env | index($rev) != null' >/dev/null
docker tag "$image" travelcanary-worker
