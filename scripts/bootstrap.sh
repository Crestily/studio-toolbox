#!/usr/bin/env bash
# Restore the studio workspace. The repo is public: no token is needed to clone or pull. Safe to re-run.
# Usage: bash scripts/bootstrap.sh [destination]     (default: /downloads/studio-toolbox)
# Pushing needs a token: see scripts/commit.sh.
set -e
DEST="${1:-/downloads/studio-toolbox}"
REPO="https://github.com/Crestily/studio-toolbox.git"
if [ -d "$DEST/.git" ]; then git -C "$DEST" pull --ff-only; echo "studio updated at $DEST"
else git clone "$REPO" "$DEST"; echo "studio restored at $DEST"; fi
