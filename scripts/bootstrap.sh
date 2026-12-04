#!/usr/bin/env bash
# Self-restore the studio workspace after a sandbox reset. Safe to re-run.
# Usage: bash bootstrap.sh [destination]     (default: /downloads/studio)
set -e
DEST="${1:-/downloads/studio}"
REPO="https://github.com/Crestily/studio-toolbox.git"
TOKEN_FILE="${STUDIO_GH_TOKEN:-/tmp/github_pat}"

if [ ! -s "$TOKEN_FILE" ]; then
  TOKEN_FILE=$(tools vault write-file --name "GitHub PAT studio-toolbox push" --key password --return-channel none --json | sed -n 's/.*"path"[": ]*"\([^"]*\)".*/\1/p')
fi
[ -s "$TOKEN_FILE" ] || { echo "ERROR: no GitHub token available (vault write-file failed or was not approved)"; exit 1; }

HELPER="!f() { echo username=x-access-token; echo password=\$(cat \"$TOKEN_FILE\"); }; f"
if [ -d "$DEST/.git" ]; then
  git -C "$DEST" -c credential.helper="$HELPER" pull --ff-only
  echo "studio updated at $DEST"
else
  git -c credential.helper="$HELPER" clone "$REPO" "$DEST"
  echo "studio restored at $DEST"
fi
