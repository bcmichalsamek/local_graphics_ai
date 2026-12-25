#!/usr/bin/env bash
# Prepare and publish this repository to GitHub.
#
# Usage:
#   ./setup_github.sh [remote-url]
#
# Default remote: https://github.com/bcmichalsamek/local-graphics-ai.git
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

REMOTE_URL="${1:-https://github.com/bcmichalsamek/local-graphics-ai.git}"
BRANCH="$(git branch --show-current)"
BRANCH="${BRANCH:-master}"

if [ -n "$(git status --porcelain)" ]; then
  echo "Working tree is not clean. Commit or stash changes before publishing." >&2
  git status --short >&2
  exit 1
fi

if git remote get-url origin >/dev/null 2>&1; then
  echo "Updating origin -> $REMOTE_URL"
  git remote set-url origin "$REMOTE_URL"
else
  echo "Adding origin -> $REMOTE_URL"
  git remote add origin "$REMOTE_URL"
fi

echo "Repository is ready to publish:"
echo "  Branch: $BRANCH"
echo "  Tags:   $(git tag -l | tr '\n' ' ')"
echo ""
echo "Publishing with:"
echo "  git push -u origin $BRANCH"
echo "  git push origin --tags"
echo ""
echo "The Release Binaries workflow will build linux-amd64, win64, and"
echo "linux-rpi artifacts and attach them to the GitHub Release for v* tags."
