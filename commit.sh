#!/usr/bin/env bash
# Snapshot the studio: commit everything and push to GitHub.
# Usage: bash commit.sh "what changed"     (run from anywhere)
set -e
DEST="${STUDIO_DIR:-/downloads/studio}"
MSG="${1:-studio backup $(date +%H%M)}"
TOKEN_FILE="${STUDIO_GH_TOKEN:-/tmp/github_pat}"

if [ ! -s "$TOKEN_FILE" ]; then
  TOKEN_FILE=$(tools vault write-file --name "GitHub PAT studio-toolbox push" --key password --return-channel none --json | sed -n 's/.*"path"[": ]*"\([^"]*\)".*/\1/p')
fi
[ -s "$TOKEN_FILE" ] || { echo "ERROR: no GitHub token available (vault write-file failed or was not approved)"; exit 1; }

HELPER="!f() { echo username=x-access-token; echo password=\$(cat \"$TOKEN_FILE\"); }; f"
git -C "$DEST" add -A
git -C "$DEST" commit -m "$MSG" || { echo "nothing to commit"; exit 0; }
git -C "$DEST" -c credential.helper="$HELPER" push origin HEAD:main
echo "pushed: $MSG"
