#!/usr/bin/env bash
# check_tree.sh: does every COMMITTED binary artefact still load? Reads the object store, not the working tree, so it sees what
# somebody else's fresh clone gets. Prints the readable/broken counts and exits 1 if any is broken.
#   bash scripts/check_tree.sh
# Method proven by the buildings builder from a detached worktree; this is the same check against the blobs, so it needs no
# checkout and cannot be fooled by a good working copy sitting on top of a bad object.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ROOT/scripts/gate.py" --blobs "$@"
