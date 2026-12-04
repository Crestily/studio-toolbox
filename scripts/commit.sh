#!/usr/bin/env bash
# Commit everything in this clone and push it. Works from a fresh anonymous clone.
# Usage: bash scripts/commit.sh "what changed" [branch] [token-file]        (branch defaults to main; BRANCH=name also works)
# Needs ONE thing a fresh agent may not have: the push token. Looked up in this order, first hit wins:
#   1. file named by $STUDIO_GH_TOKEN      2. /tmp/github_pat      3. `tools vault write-file` (only if `tools` runs in this box)
# If none works the script prints the exact one-line fix and exits 2. The token is never written into .git/config or printed.
# Exit codes: 0 pushed, 2 no token, 3 rebase conflict, 4 push refused.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MSG="${1:-studio backup $(date +%H%M)}"; BRANCH="${2:-${BRANCH:-main}}"; [ -n "${3:-}" ] && STUDIO_GH_TOKEN="$3"
NAME="${GIT_AUTHOR_NAME:-$(git -C "$ROOT" config user.name || true)}"; NAME="${NAME:-studio agent}"
MAIL="${GIT_AUTHOR_EMAIL:-$(git -C "$ROOT" config user.email || true)}"; MAIL="${MAIL:-studio-agent@users.noreply.github.com}"
TOKEN_NAME="GitHub PAT studio-toolbox push"
HOWTO="Get the token in the box where 'tools' works:  tools vault write-file --name '$TOKEN_NAME' --key password --return-channel none  (prints a path), then run:  STUDIO_GH_TOKEN=<that path> bash scripts/commit.sh \"msg\".  If it answers sandbox_not_allowed, give its approval_url to your parent."

TOKEN_FILE="${STUDIO_GH_TOKEN:-}"
[ -s "$TOKEN_FILE" ] || TOKEN_FILE=/tmp/github_pat
if [ ! -s "$TOKEN_FILE" ] && command -v tools >/dev/null 2>&1; then
  out="$(tools vault write-file --name "$TOKEN_NAME" --key password --return-channel none --json 2>&1 || true)"
  TOKEN_FILE="$(printf '%s' "$out" | sed -n 's/.*"path"[": ]*"\([^"]*\)".*/\1/p')"
fi
if [ ! -s "${TOKEN_FILE:-}" ]; then echo "NO PUSH TOKEN. $HOWTO" >&2; exit 2; fi

# the token reaches git through askpass only: never the remote URL, never .git/config
ASK="$(mktemp)"; trap 'rm -f "$ASK" "$ASK.err"' EXIT
printf '#!/bin/sh\ncase "$1" in *sername*) echo x-access-token;; *) cat "%s";; esac\n' "$TOKEN_FILE" > "$ASK"; chmod 700 "$ASK"
G=(git -C "$ROOT" -c user.name="$NAME" -c user.email="$MAIL")
export GIT_ASKPASS="$ASK" GIT_TERMINAL_PROMPT=0

"${G[@]}" add -A
"${G[@]}" commit -q -m "$MSG" || echo "nothing new to commit (pushing any earlier local commits)"
"${G[@]}" pull -q --rebase origin "$BRANCH" 2>/dev/null || true       # branch may not exist yet; a real conflict shows below
if [ -d "$ROOT/.git/rebase-merge" ] || [ -d "$ROOT/.git/rebase-apply" ]; then
  echo "REBASE CONFLICT in: $("${G[@]}" diff --name-only --diff-filter=U | tr '\n' ' ')" >&2
  echo "Fix: edit those files (keep both sides for append-only docs like docs/LOG.md), git add them, GIT_EDITOR=true git rebase --continue, rerun this script." >&2; exit 3
fi
if "${G[@]}" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ASK.err"; then echo "pushed to $BRANCH: $MSG"; exit 0; fi
sed "s#$(cat "$TOKEN_FILE")#***#g" "$ASK.err" >&2
echo "PUSH FAILED. 401/403 = token missing, expired or not allowed for this repo. $HOWTO  Other errors: pull again and rerun." >&2; exit 4
