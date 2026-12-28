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

if ! command -v git-lfs >/dev/null 2>&1; then
  echo "git-lfs is not installed. Install it first (e.g. apt install git-lfs)." >&2
  exit 1
fi
git lfs install --local >/dev/null

# Make sure release binaries covered by .gitattributes are real LFS objects.
if git ls-files | grep -qE '^release/.*/generate'; then
  if ! git lfs ls-files | grep -qE 'release/.*/generate'; then
    echo "Release generate binary is not tracked by Git LFS." >&2
    echo "Fix .gitattributes and re-add release binaries before publishing." >&2
    exit 1
  fi
  if ! git lfs fsck >/dev/null 2>&1; then
    echo "Git LFS object check failed. Run 'git lfs fsck' for details." >&2
    exit 1
  fi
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
echo "  LFS:    $(git lfs ls-files | tr '\n' ';')"
echo ""
echo "Publishing with:"
echo "  git push -u origin $BRANCH"
echo "  git push origin --tags"
echo ""
echo "Git LFS objects are uploaded by the pre-push hook during 'git push'."
echo "If you need to upload them separately: git lfs push --all origin"
echo "The Release Binaries workflow will build linux-x86_64, windows-x86_64, and"
echo "linux-arm64 artifacts and attach them to the GitHub Release for v* tags."
