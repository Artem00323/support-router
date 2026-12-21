#!/usr/bin/env bash
set -euo pipefail
tag="support-router:$(git rev-parse --short HEAD)"
docker build -t "$tag" .
for version in v1 v2 v1 v2; do
  cid=$(docker run --rm -d -p 127.0.0.1:8000:8000 -e MODEL_VERSION="$version" "$tag")
  trap 'docker logs "$cid"; docker stop "$cid"' EXIT
  python scripts/smoke.py "$version"
  docker logs "$cid"
  docker stop "$cid"
  trap - EXIT
done
