#!/usr/bin/env bash
# Publish dist/*.exe as a GitHub release named after the version in pyproject.toml.
# Run by .github/workflows/build-app.yml.
set -euo pipefail

version=$(sed -n 's/^version = "\(.*\)"$/\1/p' pyproject.toml)
tag="v$version"

if [[ "$GITHUB_REF" == refs/tags/* && "$GITHUB_REF_NAME" != "$tag" ]]; then
  echo "::error::The tag is $GITHUB_REF_NAME but this code is version $version, so nothing was published."
  exit 1
fi

if ! files=$(gh release view "$tag" --json assets --jq '.assets | length' 2>/dev/null); then
  gh release create "$tag" dist/*.exe --target "$GITHUB_SHA" --title "Auto Toolkit $version" --generate-notes --latest
elif [[ "$files" == 0 ]]; then
  gh release upload "$tag" dist/*.exe  # published by hand, still waiting for its files
else
  echo "$tag is already published."
fi
