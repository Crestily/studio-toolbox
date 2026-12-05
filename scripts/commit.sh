#!/usr/bin/env bash
# Commit everything in this clone and push it. Works from a fresh anonymous clone.
# Usage: bash scripts/commit.sh "what changed" [branch] [token-file]        (branch defaults to main; BRANCH=name also works)
# Needs ONE thing a fresh agent may not have: the push token. Looked up in this order, first hit wins:
#   1. file named by $STUDIO_GH_TOKEN      2. /tmp/github_pat      3. `tools vault write-file` (only if `tools` runs in this box)
# If none works the script prints the exact one-line fix and exits 2. The token is never written into .git/config or printed.
# Exit codes: 0 pushed, 2 no token, 3 rebase conflict, 4 push refused (real git error printed), 5 mesh gate blocked,
#             6 pin gate blocked (a pin that was green at the baseline is red now), 7 a staged blob does not open.
# Push failure handling: the script reads the actual git error. A non-fast-forward means the branch moved
# under you (it usually has - many agents push to main); the script rebases with the token insteadOf prefix
# and retries in a FETCH-REBASE-PUSH loop (up to MAX_PUSH_TRIES, default 5). It never guesses "token missing" for a git-shaped failure. No -X theirs, ever.
# LOG rule: nobody edits docs/LOG.md. Append to your own LOG_<subject>.md at the repo root. Changes staged
# to docs/LOG.md are unstaged with a note, not committed.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="full"; ALLOW_DRIFT=""; DRIFT_NOTE=""   # ALWAYS BOUND: it is printed on the SUCCESS path (line ~158 and in the
                                         # retry loop), and it is only ever ASSIGNED inside the drift branches. Unbound under set -u,
                                         # it killed the script AFTER a successful push and BEFORE post_push_checks: every push read as a
                                         # failure and every careful agent re-ran both gates for nothing. A success path that cannot reach
                                         # its own post-check reports failure.
_args=()
for _a in "$@"; do
  case "$_a" in
    --gates) MODE="gates" ;;
    --push)  MODE="push" ;;
    --allow-drift) ALLOW_DRIFT="1" ;;
    *) _args+=("$_a") ;;
  esac
done
set -- "${_args[@]+"${_args[@]}"}"
STAMP="$ROOT/.git/studio_gate_stamp"
MSG="${1:-studio backup $(date +%H%M)}"; BRANCH="${2:-${BRANCH:-main}}"; [ -n "${3:-}" ] && STUDIO_GH_TOKEN="$3"
GATE_BOUND="${STUDIO_GATE_BOUND:-60}"     # seconds. A gate with no bound is a gate that can be skipped by running out of clock.
PIN_BOUND="${STUDIO_PIN_BOUND:-100}"      # seconds, and it MUST stay under the 120 s call window. A bound longer than the window
                                         # it is measured in can never fire: the harness kills the call first (exit 124), which is
                                         # indistinguishable from a hang. 240 s was set here for a while and never printed once - it
                                         # was a claim about behaviour that could not happen. The pin set is ~95 s of that 100, and
                                         # ~80 s of it is one file (test_slab1_seam), which is why the bound and the scope flag exist.
NAME="${GIT_AUTHOR_NAME:-$(git -C "$ROOT" config user.name || true)}"; NAME="${NAME:-studio agent}"
MAIL="${GIT_AUTHOR_EMAIL:-$(git -C "$ROOT" config user.email || true)}"; MAIL="${MAIL:-studio-agent@users.noreply.github.com}"
TOKEN_NAME="GitHub PAT studio-toolbox push"
HOWTO="Get the token in the box where 'tools' works:  tools vault write-file --name '$TOKEN_NAME' --key password --return-channel none  (prints a path), then run:  STUDIO_GH_TOKEN=<that path> bash scripts/commit.sh \"msg\".  If it answers sandbox_not_allowed, give its approval_url to your parent."

TOKEN_FILE=""    # resolved AFTER the commit: a missing credential must never look like an empty commit

ERR="$(mktemp)"
# STATE ON EVERY EXIT PATH. A commit and a push are two irreversible things, and a command timeout can kill the script between
# them: the kernel's own 115 s window did exactly that, leaving 7c2c584 unpushed while the agent believed it had pushed. From the
# agent's side a half-completed push looks identical to a completed one, so the state has to be STATED rather than inferred.
COMMITTED=""; PUSHED=""; ORIGIN_AT_START="$(git -C "$ROOT" rev-parse --short origin/main 2>/dev/null || echo '?')"
report_state() {
  if [ -n "$COMMITTED" ] && [ -z "$PUSHED" ]; then
    echo "COMMITTED, NOT PUSHED: your commit is $(git -C "$ROOT" rev-parse --short HEAD) and origin/$BRANCH was $ORIGIN_AT_START when this run started. THE WORK IS IN THE LOCAL REPO AND IS NOT ON ORIGIN. Push it with: bash scripts/commit.sh --push" >&2
  fi
  rm -f "$ERR"
}
trap report_state EXIT
trap 'exit 143' TERM INT
mask() { sed "s#$(cat "$TOKEN_FILE")#***#g"; }
G=(git -C "$ROOT" -c user.name="$NAME" -c user.email="$MAIL")
export GIT_TERMINAL_PROMPT=0

tree_stamp() { ( cd "$ROOT" && { git rev-parse HEAD; git status --porcelain | git hash-object --stdin; } | git hash-object --stdin ); }
BEFORE="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)"
"${G[@]}" add -A
if ! "${G[@]}" diff --cached --quiet -- docs/LOG.md; then
  "${G[@]}" reset -q -- docs/LOG.md
  echo "NOTE: docs/LOG.md changes NOT committed. Rule: nobody edits docs/LOG.md - append to your own LOG_<subject>.md at the repo root." >&2
fi
# STAGED BLOB CHECK (milliseconds, before the commit exists): a binary validated only on the way out is validated too late. The
# truncated export was written, staged, committed and pushed without anything opening it, and the first thing to read it was a gate
# days later in somebody else's clone. This opens the staged bytes of every binary THIS commit adds or CHANGES - a pass rewrites its
# export in place, so a modified npz is the common case and a check on new paths only would miss it - and it looks at this commit's
# paths only, never at history, so it costs milliseconds. The bound is 20 s and a bound that expires says so instead of blaming a blob.
if [ -f "$ROOT/scripts/gate.py" ]; then
  staged_out="$(cd "$ROOT" && timeout 20 python3 scripts/gate.py --staged 2>&1)"; _sbrc=$?
  if [ "$_sbrc" = "124" ]; then
    echo "COMMIT BLOCKED: scripts/gate.py --staged exceeded its 20 s bound. Nothing was committed." >&2
    exit 7
  fi
  if [ "$_sbrc" != "0" ]; then
    echo "$staged_out" >&2
    echo "COMMIT BLOCKED BY scripts/gate.py --staged (exit 7): a binary this commit stages does not open. Nothing was committed, so no half-written blob entered the object store." >&2
    exit 7
  fi
  printf '%s\n' "$staged_out" | tail -1
fi
if "${G[@]}" commit -q -m "$MSG"; then COMMITTED="1"; else echo "nothing new to commit (pushing any earlier local commits)"; fi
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
if [ "$MODE" = "push" ]; then
  echo "PUSH MODE (--push): THE GATES ARE NOT RUN BY THIS CALL. Run 'bash scripts/commit.sh --gates' first and print its output." >&2
fi
_t_gate=$(date +%s)
if [ "$MODE" != "push" ] && [ -f "$ROOT/scripts/gate.py" ]; then
  # THREE WINDOWS, NOT ONE, and it says so in the output rather than in a doc: with origin moving every few minutes, --scope origin/main
  # pulls OTHER agents' changed files into the pin set, so --gates alone can take most of a 120 s call. Measured tonight: gates ~20 s
  # (mesh) + the scoped pin set (65-130 s), push seconds, the post-push blob check ~2 min for 1640 blobs. Run them as separate calls;
  # an agent that discovers this by being killed learns the wrong lesson about its own work.
  echo "NOTE: gates, push and the post-push blob check are THREE separate windows (~20 s mesh + 65-130 s scoped pins; push seconds; ~2 min blob check). Run --gates, then --push, in separate calls." >&2
  if ! gate_out="$(cd "$ROOT" && timeout "$GATE_BOUND" python3 scripts/gate.py --check --no-blobs 2>&1)"; then
    echo "$gate_out" >&2
    echo "PUSH BLOCKED BY scripts/gate.py (exit 5, or its ${GATE_BOUND}s bound expired). Fix the NEW open array(s) above, or if the defect is expected and owned, record it with: python3 scripts/gate.py --record" >&2
    exit 5
  fi
  echo "gate.py --check (--no-blobs) $(( $(date +%s) - _t_gate ))s, bound ${GATE_BOUND}s"
  printf '%s\n' "$gate_out" | tail -2
fi

# PIN GATE: a pin that was GREEN at the recorded baseline and is RED now refuses the push. Two pins sat red on main tonight from
# an unannounced core edit (component_roles left V unbound), and a pin that is not run is documentation. The rule is the
# regression rule, not "all green", so work in progress can be red without letting finished work break.
# STUDIO_PINS=off is the deliberate escape hatch: it prints loudly, it does not hide.
if [ "${STUDIO_PINS:-on}" = "off" ]; then
  echo "NOTE: PIN GATE SKIPPED (STUDIO_PINS=off). The pins were NOT run for this push." >&2
elif [ "$MODE" != "push" ] && [ -f "$ROOT/scripts/pins.py" ]; then
  _t_pin=$(date +%s)
  # SCOPED BY DEFAULT: the pins the diff can reach, against origin/main, expanded through imports. The full set is 90 s and 80 s of
  # it is one file that has nothing to do with most commits; a gate whose cost is unrelated to the change teaches agents to route
  # around it. The pass line says how many were skipped, so a scoped pass never reads as a full one. STUDIO_PINS_SCOPE=all runs everything.
  _scope_arg="--scope origin/main"
  [ "${STUDIO_PINS_SCOPE:-}" = "all" ] && _scope_arg=""
  # THE PIN SET RUNS AS UNITS, NOT AS ONE INVOCATION. --gates was 114 s of wall (26 s mesh + 88 s scoped pins) against a 118 s call
  # window: a four-second margin on a box that swings 2.1x on the same binary is a coin flip with a green face on it. Each unit gets
  # its own invocation and its own bound, and a unit whose annotated cost is within 30 per cent of the window is REFUSED by pins.py
  # before it runs (exit 8) rather than killed mid-way.
  _units="${STUDIO_PIN_UNITS:-3}"
  _budget="${STUDIO_GATE_BUDGET:-85}"
  # RESUMABLE, A UNIT PER INVOCATION'S WORTH OF WALL. One --gates call was 114 s against a 118 s window. Each unit is well inside it, so
  # a unit that hangs is the only thing lost, and a unit whose annotated cost is within 30 per cent of the window is refused by pins.py
  # before it starts. The state file remembers which units ran ON THIS TREE: another tree resets it, and --push cannot happen until every
  # unit has run, because the stamp is only written when the set is complete.
  _state="$ROOT/.git/pin_units_state"
  _ts="$(tree_stamp)"
  if [ ! -s "$_state" ] || [ "$(head -1 "$_state")" != "$_ts" ]; then printf '%s\n' "$_ts" > "$_state"; fi
  _t_pin_start=$(date +%s)
  _pin_rc=0
  pin_out=""
  for _u in $(seq 1 "$_units"); do
    grep -qx "$_u" <(tail -n +2 "$_state") && continue
    if [ $(( $(date +%s) - _t_pin_start )) -ge "$_budget" ]; then
      echo "PIN UNITS: ${_budget}s budget reached, unit(s) still to run. Run --gates again - it resumes where it stopped." >&2
      break
    fi
    _one="$(cd "$ROOT" && timeout "$PIN_BOUND" python3 scripts/pins.py --check $_scope_arg --group "$_u" --of "$_units" 2>&1)" || _pin_rc=$?
    pin_out="${pin_out}${_one}
"
    [ "$_pin_rc" = "0" ] && printf '%s\n' "$_u" >> "$_state"
    [ "$_pin_rc" = "0" ] || break
  done
  _pin_rc=${_pin_rc:-0}
  _missing="$(comm -13 <(tail -n +2 "$_state" | sort -n) <(seq 1 "$_units" | sort -n) | tr '\n' ' ')"
  if [ "$_pin_rc" = "0" ] && [ -n "$_missing" ]; then
    printf '%s\n' "$pin_out" | grep -E '^ALL OK|^GROUP' | tail -2
    echo "GATES INCOMPLETE: pin unit(s) ${_missing}have not run on this tree. Run --gates again to finish them; --push refuses until every unit has run, because the stamp is only written on a complete set." >&2
    exit 0
  fi
  if [ "$_pin_rc" = "7" ]; then
    printf '%s\n' "$pin_out" | tail -4 >&2
    echo "PUSH BLOCKED BY A TIMEOUT (exit 7), NOT BY A WRONG NUMBER. Nothing about the timed-out file(s) above was measured; the box is shared (nproc $(nproc 2>/dev/null || echo '?'), load $(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo '?')). Re-run that file alone - 'python3 scripts/pins.py --check --group K --of N' runs one unit - and push when it is green." >&2
    exit 7
  fi
  if [ "$_pin_rc" != "0" ]; then
    echo "$pin_out" >&2
    # WHICH FILE: a bound that expires must say where it got to. pins.py flushes per file, so the tail of its output names the file
    # it was in when the clock ran out - "it printed nothing" and "it hung" must never be the same observation.
    printf '%s\n' "$pin_out" | tail -4 >&2
    echo "PUSH BLOCKED BY scripts/pins.py (exit 6). Either a red test refuses the push - fix it, register it in expected_red.txt if it is red on purpose, or if the pin is out of date update it in the same commit and run: python3 scripts/pins.py --record - OR its ${PIN_BOUND}s bound expired, in which case the last file line above is where it was." >&2
    exit 6
  fi
  echo "pins.py --check $(( $(date +%s) - _t_pin ))s, bound ${PIN_BOUND}s"
  printf '%s\n' "$pin_out" | tail -1
fi

# THE STAMP: what the gates were run on. --push refuses when the tree has moved since, because a gate that ran on a different tree
# is a gate that ran on nothing. The escape exists (--allow-drift) and it is RECORDED in the push line, rather than impossible.

if [ "$MODE" = "gates" ]; then
  tree_stamp > "$STAMP"
  echo "GATES DONE (--gates): nothing was pushed. Stamp $(cut -c1-8 "$STAMP") written. Push it with: bash scripts/commit.sh --push"
  exit 0
fi
if [ "$MODE" = "push" ] && [ -s "$STAMP" ]; then
  _was="$(cat "$STAMP")"; _now="$(tree_stamp)"
  if [ "$_was" != "$_now" ]; then
    if [ -n "$ALLOW_DRIFT" ]; then
      echo "DRIFT ALLOWED (--allow-drift): the gates ran on $(printf '%s' "$_was" | cut -c1-8), the tree is now $(printf '%s' "$_now" | cut -c1-8). Recorded in the push line." >&2
      DRIFT_NOTE=" [DRIFT: gated $(printf '%s' "$_was" | cut -c1-8), pushed $(printf '%s' "$_now" | cut -c1-8)]"
    else
      echo "PUSH REFUSED: the tree changed since the last --gates run (stamp $(printf '%s' "$_was" | cut -c1-8), now $(printf '%s' "$_now" | cut -c1-8)). Run --gates again, or pass --allow-drift and it will be recorded in the push line." >&2
      exit 7
    fi
  else
    echo "gate stamp matches: the gates ran on this exact tree ($(printf '%s' "$_now" | cut -c1-8))"
  fi
elif [ "$MODE" = "push" ]; then
  echo "PUSH MODE (--push) with NO GATE STAMP: the gates have never been run by --gates in this clone, so this push carries no evidence." >&2
  [ -z "$ALLOW_DRIFT" ] && exit 7
  DRIFT_NOTE=" [DRIFT: no gate stamp]"
fi

# POST-PUSH CHECKS: informative, unbounded, and they run AFTER the object exists on origin. A check that gates the push must be
# bounded and fast; a check that only reports can take its two minutes. The blob load is the second kind.
post_push_checks() {
  echo "POST-PUSH CHECKS (after the push; informative only):"
  _r="$(cd "$ROOT" && python3 -c "import sys; sys.path.insert(0,'core'); import bool1 as b; print(b.REPAIR_ON_DEFECT)" 2>/dev/null || echo '?')"
  echo "  REPAIR_ON_DEFECT: $_r   (seventh provenance axis: a repaired body is not the body that was declared)"
  if [ -f "$ROOT/scripts/check_tree.sh" ]; then
    bash "$ROOT/scripts/check_tree.sh" 2>&1 | tail -3 | sed 's/^/  /'
  fi
}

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
if "${G[@]}" -c "$TOK" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ERR"; then PUSHED="1"; echo "pushed to $BRANCH: $MSG${DRIFT_NOTE:-}"; post_push_checks; exit 0; fi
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
      PUSHED="1"; echo "pushed to $BRANCH after $try attempts: $MSG${DRIFT_NOTE:-}"; post_push_checks; exit 0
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
