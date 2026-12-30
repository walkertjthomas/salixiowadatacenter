#!/usr/bin/env bash
# Commit files to main and publish them. Usage: publish.sh "commit message" file...
set -euo pipefail
message=$1
shift
git add -- "$@"
if git diff --cached --quiet; then exit 0; fi
git commit --quiet -m "$message"
git pull --quiet --rebase origin main
git push --quiet origin main
# GitHub does not publish commits made by a workflow, so ask for the publish.
gh api --silent -X POST "repos/$GITHUB_REPOSITORY/pages/builds"
echo "Published: $message"
