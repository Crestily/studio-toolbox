#!/usr/bin/env bash
# Commit everything in this clone and push it. Works from a fresh anonymous clone.
# Usage: bash scripts/commit.sh "what changed" [branch] [token-file]        (branch defaults to main; BRANCH=name also works)
# Needs ONE thing a fresh agent may not have: the push token. Looked up in this order, first hit wins:
#   1. file named by $STUDIO_GH_TOKEN      2. /tmp/github_pat      3. `tools vault write-file` (only if `tools` runs in this box)
# If none works the script prints the exact one-line fix and exits 2. The token is never written into .git/config or printed.
# Exit codes: 0 pushed, 2 no token, 3 rebase conflict, 4 push refused (real git error printed), 5 mesh gate blocked,
#             6 pin gate blocked (a pin that was green at the baseline is red now).
# Push failure handling: the script reads the actual git error. A non-fast-forward means the branch moved
# under you (it usually has - many agents push to main); the script rebases with the token insteadOf prefix
# and retries in a FETCH-REBASE-PUSH loop (up to MAX_PUSH_TRIES, default 5). It never guesses "token missing" for a git-shaped failure. No -X theirs, ever.
# LOG rule: nobody edits docs/LOG.md. Append to your own LOG_<subject>.md at the repo root. Changes staged
# to docs/LOG.md are unstaged with a note, not committed.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MSG="${1:-studio backup $(date +%H%M)}"; BRANCH="${2:-${BRANCH:-main}}"; [ -n "${3:-}" ] && STUDIO_GH_TOKEN="$3"
NAME="${GIT_AUTHOR_NAME:-$(git -C "$ROOT" config user.name || true)}"; NAME="${NAME:-studio agent}"
MAIL="${GIT_AUTHOR_EMAIL:-$(git -C "$ROOT" config user.email || true)}"; MAIL="${MAIL:-studio-agent@users.noreply.github.com}"
TOKEN_NAME="GitHub PAT studio-toolbox push"
HOWTO="Get the token in the box where 'tools' works:  tools vault write-file --name '$TOKEN_NAME' --key password --return-channel none  (prints a path), then run:  STUDIO_GH_TOKEN=<that path> bash scripts/commit.sh \"msg\".  If it answers sandbox_not_allowed, give its approval_url to your parent."

TOKEN_FILE=""    # resolved AFTER the commit: a missing credential must never look like an empty commit

ERR="$(mktemp)"; trap 'rm -f "$ERR"' EXIT
mask() { sed "s#$(cat "$TOKEN_FILE")#***#g"; }
G=(git -C "$ROOT" -c user.name="$NAME" -c user.email="$MAIL")
export GIT_TERMINAL_PROMPT=0

BEFORE="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)"
"${G[@]}" add -A
if ! "${G[@]}" diff --cached --quiet -- docs/LOG.md; then
  "${G[@]}" reset -q -- docs/LOG.md
  echo "NOTE: docs/LOG.md changes NOT committed. Rule: nobody edits docs/LOG.md - append to your own LOG_<subject>.md at the repo root." >&2
fi
"${G[@]}" commit -q -m "$MSG" || echo "nothing new to commit (pushing any earlier local commits)"
# PROVENANCE: if this commit touched core/, say so with the hash, because it invalidates every number measured before it.
AFTER="$(git -C "$ROOT" rev-parse HEAD)"
if [ -n "$BEFORE" ] && [ "$BEFORE" != "$AFTER" ]; then
  CCH="$(git -C "$ROOT" diff --name-only "$BEFORE" "$AFTER" -- core/ || true)"
  if [ -n "$CCH" ]; then
    echo "CORE EDIT $(git -C "$ROOT" rev-parse --short "$AFTER"): core/ changed - $(printf '%s' "$CCH" | tr '\n' ' ')" >&2
    echo "  Announce it: numbers measured before $(git -C "$ROOT" rev-parse --short "$BEFORE") are not comparable with numbers measured after. README section: provenance." >&2
  fi
fi

# PRE-PUSH GATE (mesh): a scene whose exports fail the gate cannot be pushed without the author seeing it.
# --check blocks only NEW open arrays (a known-open array being fixed is progress, not a failure).
if [ -f "$ROOT/scripts/gate.py" ]; then    # ALWAYS run it: skipping it when exports/ is empty made it report a clean pass over nothing
  if ! gate_out="$(cd "$ROOT" && python3 scripts/gate.py --check 2>&1)"; then
    echo "$gate_out" >&2
    echo "PUSH BLOCKED BY scripts/gate.py (exit 5). Fix the NEW open array(s) above, or if the defect is expected and owned, record it with: python3 scripts/gate.py --record" >&2
    exit 5
  fi
  [ -n "$gate_out" ] && echo "$gate_out" >&2
fi

# PIN GATE: a pin that was GREEN at the recorded baseline and is RED now refuses the push. Two pins sat red on main tonight from
# an unannounced core edit (component_roles left V unbound), and a pin that is not run is documentation. The rule is the
# regression rule, not "all green", so work in progress can be red without letting finished work break.
# STUDIO_PINS=off is the deliberate escape hatch: it prints loudly, it does not hide.
if [ "${STUDIO_PINS:-on}" = "off" ]; then
  echo "NOTE: PIN GATE SKIPPED (STUDIO_PINS=off). The pins were NOT run for this push." >&2
elif [ -f "$ROOT/scripts/pins.py" ]; then
  if ! pin_out="$(cd "$ROOT" && python3 scripts/pins.py --check 2>&1)"; then
    echo "$pin_out" >&2
    echo "PUSH BLOCKED BY scripts/pins.py (exit 6): a pin that was green at the recorded baseline is red now. Fix it, or if the change is intended, update the pin in the same commit and run: python3 scripts/pins.py --record" >&2
    exit 6
  fi
  printf '%s\n' "$pin_out" | tail -1
fi

# THE PUSH CREDENTIAL IS RESOLVED HERE, AFTER THE COMMIT AND AFTER THE GATES. It used to be looked up at the top, so a clone with no
# token at /tmp/github_pat exited 2 BEFORE committing anything and left its work only in a working tree the next run might not
# inherit. A missing credential must never look like an empty commit: commit locally first, then fail on the PUSH, naming the path.
TOKEN_FILE="${STUDIO_GH_TOKEN:-}"
[ -s "$TOKEN_FILE" ] || TOKEN_FILE=/tmp/github_pat
if [ ! -s "$TOKEN_FILE" ] && command -v tools >/dev/null 2>&1; then
  out="$(tools vault write-file --name "$TOKEN_NAME" --key password --return-channel none --json 2>&1 || true)"
  TOKEN_FILE="$(printf '%s' "$out" | sed -n 's/.*"path"[": ]*"\([^"]*\)".*/\1/p')"
fi
if [ ! -s "${TOKEN_FILE:-}" ]; then
  echo "NO PUSH TOKEN - NOTHING WAS PUSHED. The work IS committed locally at $(git -C "$ROOT" rev-parse --short HEAD): push it once a token exists, or rerun this script with STUDIO_GH_TOKEN=<path>. $HOWTO" >&2
  exit 2
fi
TOK="url.https://x-access-token:$(cat "$TOKEN_FILE")@github.com/.insteadOf=https://github.com/"
if "${G[@]}" -c "$TOK" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ERR"; then echo "pushed to $BRANCH: $MSG"; exit 0; fi
mask < "$ERR" >&2

if grep -qiE "non-fast-forward|fetch first|failed to push some refs|stale info|tip of your current branch" "$ERR"; then
  echo "CAUSE: non-fast-forward - origin/$BRANCH moved under this clone (normal on this repo: many agents push to main). Rebasing onto it and retrying the push once." >&2
  PRE_PULL="$(git -C "$ROOT" rev-parse HEAD)"
  # FETCH FIRST: without it the rebase can be told about a remote that has already moved again, and the retry reports
  # "PUSH FAILED AGAIN after a clean rebase" when the rebase was fine and the branch had simply moved twice.
  "${G[@]}" -c "$TOK" fetch -q origin "$BRANCH" >"$ERR" 2>&1 || true
  if ! "${G[@]}" -c "$TOK" pull --rebase origin "$BRANCH" >"$ERR" 2>&1; then
    mask < "$ERR" >&2
    if [ -d "$ROOT/.git/rebase-merge" ] || [ -d "$ROOT/.git/rebase-apply" ]; then
      echo "REBASE CONFLICT in: $("${G[@]}" diff --name-only --diff-filter=U | tr '\n' ' ')" >&2
      echo "Fix: edit those files (append-only logs: keep BOTH sides), git add them, GIT_EDITOR=true git rebase --continue, rerun this script. Never use -X theirs: it silently deletes other agents' entries." >&2; exit 3
    fi
    echo "PULL FAILED before the rebase could start (see the git error above). Fix that and rerun." >&2; exit 4
  fi
  # A rebase rewrites the working tree of ANY other agent mid-run in this clone. Print what came in, with hashes.
  echo "PULL BROUGHT IN (the tree under any running build just changed):" >&2
  git -C "$ROOT" log --oneline "$PRE_PULL..origin/$BRANCH" | sed 's/^/  /' >&2
  echo "  Any run that started before this must re-stamp its numbers: core/prov1.py snapshot() + check_unchanged()." >&2
  # RETRY LOOP, NOT A SECOND ATTEMPT. On a repo where many agents push to main, a single retry loses the race again:
  # measured twice in one evening ("PUSH FAILED AGAIN after a clean rebase" when the remote had simply moved once more,
  # and a hand fetch + rebase + push went through both times). Each retry therefore FETCHES FIRST and rebases onto
  # whatever arrived while the previous attempt was being rejected, up to MAX_PUSH_TRIES.
  MAX_PUSH_TRIES="${MAX_PUSH_TRIES:-5}"
  for try in $(seq 2 "$MAX_PUSH_TRIES"); do
    if ! "${G[@]}" -c "$TOK" fetch -q origin "$BRANCH" 2>"$ERR"; then
      mask < "$ERR" >&2; echo "FETCH FAILED on retry $try (see above). Not a race; act on that error." >&2; exit 4
    fi
    if ! "${G[@]}" merge-base --is-ancestor "origin/$BRANCH" HEAD 2>/dev/null; then
      PRE2="$(git -C "$ROOT" rev-parse HEAD)"
      if ! "${G[@]}" -c "$TOK" rebase "origin/$BRANCH" >"$ERR" 2>&1; then
        mask < "$ERR" >&2
        if [ -d "$ROOT/.git/rebase-merge" ] || [ -d "$ROOT/.git/rebase-apply" ]; then
          echo "REBASE CONFLICT in: $("${G[@]}" diff --name-only --diff-filter=U | tr '\n' ' ')" >&2
          echo "Fix: edit those files (append-only logs: keep BOTH sides), git add them, GIT_EDITOR=true git rebase --continue, rerun this script. Never use -X theirs." >&2; exit 3
        fi
        echo "REBASE FAILED on retry $try (see the git error above)." >&2; exit 4
      fi
      echo "RETRY $try rebased onto origin/$BRANCH (was $(git -C "$ROOT" rev-parse --short "$PRE2"))" >&2
    fi
    if "${G[@]}" -c "$TOK" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ERR"; then
      echo "pushed to $BRANCH after $try attempts: $MSG"; exit 0
    fi
    mask < "$ERR" >&2
    if ! grep -qiE "non-fast-forward|fetch first|failed to push some refs|stale info|tip of your current branch" "$ERR"; then
      echo "PUSH FAILED on retry $try and it is NOT a race (the git error is above). Act on that, not on guesses." >&2; exit 4
    fi
    echo "  origin/$BRANCH moved again during retry $try - fetching and trying again." >&2
  done
  echo "PUSH FAILED after $MAX_PUSH_TRIES attempts, every one a lost race. The branch is moving faster than this script can retry; push by hand." >&2; exit 4
fi

if grep -qiE "401|403|authentication failed|permission denied|could not read username" "$ERR"; then
  echo "CAUSE: authentication (see the git error above) - token missing, expired or not allowed for this repo. $HOWTO" >&2
else
  echo "CAUSE: neither auth nor a moved branch - the real git error is above. Fix that and rerun." >&2
fi
exit 4
