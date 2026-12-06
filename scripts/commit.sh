#!/usr/bin/env bash
# Commit everything in this clone and push it. Works from a fresh anonymous clone.
# Usage: bash scripts/commit.sh "what changed" [branch] [token-file]        (branch defaults to the CURRENT branch; BRANCH=name also works)
# Needs ONE thing a fresh agent may not have: the push token. Looked up in this order, first hit wins:
#   1. file named by $STUDIO_GH_TOKEN      2. /tmp/github_pat      3. `tools vault write-file` (only if `tools` runs in this box)
# If none works the script prints the exact one-line fix and exits 2. The token is never written into .git/config or printed.
# Exit codes: 0 pushed, 2 no token, 3 rebase conflict, 4 push refused (real git error printed), 5 mesh gate blocked,
#             6 pin gate blocked (a pin that was green at the baseline is red now), 7 a staged blob does not open,
#             8 a gate unit was refused before it ran (cannot report a verdict inside one window) or the set is incomplete,
#             9 this commit deletes a file that was not named with --allow-deletion=PATH.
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
_args=(); ALLOW_DEL=(); PATHS=()
for _a in "$@"; do
  case "$_a" in
    --gates) MODE="gates" ;;
    --push)  MODE="push" ;;
    --allow-drift) ALLOW_DRIFT="1" ;;
    --allow-deletion=*) ALLOW_DEL+=("${_a#--allow-deletion=}") ;;
    --paths=*) IFS=',' read -r -a _pp <<< "${_a#--paths=}"; for _p1 in "${_pp[@]}"; do [ -n "$_p1" ] && PATHS+=("$_p1"); done ;;
    *) _args+=("$_a") ;;
  esac
done
set -- "${_args[@]+"${_args[@]}"}"
STAMP="$ROOT/.git/studio_gate_stamp"
STAMP_REF="$ROOT/.git/studio_gate_stamp.ref"
STAMP_PATCH="$ROOT/.git/studio_gate_stamp.patchid"
. "$ROOT/scripts/stamp_scope.sh"   # content-scoped stamp rule: only gated paths invalidate a stamp
_cur_branch="$(git -C "$ROOT" symbolic-ref --short -q HEAD 2>/dev/null || true)"
# THE DEFAULT BRANCH IS THE ONE YOU ARE ON, not main. "It defaults to main" meant an agent that meant to push a branch pushed the
# trunk, and nothing in the output said which branch was chosen. Pushing main now has to be asked for: name it, or BRANCH=main.
MSG="${1:-}"; BRANCH="${2:-${BRANCH:-${_cur_branch:-main}}}"; [ -n "${3:-}" ] && STUDIO_GH_TOKEN="$3"
GATE_BOUND="${STUDIO_GATE_BOUND:-100}"    # seconds. A gate with no bound is a gate that can be skipped by running out of clock. It was 60 s
                                         # against a mesh gate MEASURED at 46 s tonight: fourteen seconds of margin on a box that
                                         # swings 2.1x on the same binary, so the bound would fire on healthy work. 100 s keeps it
                                         # inside the call window that enforces it.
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

# tree_stamp: HEAD plus the working tree's status, EXCLUDING the two files the gates write about themselves
# (scripts/pin_costs.json, scripts/pin_state.json). They are the instrument's bookkeeping: a stamp that moves because the gate
# recorded what it MEASURED makes every resumed run look like a new tree, and resume is the entire point of splitting the set into
# units. Excluded from the stamp, they are also excluded from this script's auto-commit, for the same reason one level down: a
# commit of pin_costs.json moves HEAD between two --gates calls and silently invalidates the units that already ran.
# THE GATE'S OWN OUTPUT IS NOT CONTENT. tree_stamp() hashed the whole working-tree status, so a completed gate left the tree
# dirty with the files the gate itself rewrote (renders/, gate_hashes.json), the push's fetch-rebase then refused to start with
# unstaged changes, and reverting them moved the stamp so the push refused for drift. Gate-then-push deadlocked whenever origin
# moved in between, which on this repo is always. Renders and the gate's own sidecars are OUTPUTS: the gate does not gate them,
# they are regenerated from the code it did gate. A new path the gate writes belongs in this pattern.
STAMP_IGNORE='(^| )(scripts/pin_costs|scripts/pin_state|gate_hashes)\.json$|(^| )renders/'
tree_stamp() { ( cd "$ROOT" && { git rev-parse HEAD; git status --porcelain | grep -vE "$STAMP_IGNORE" ; } | git hash-object --stdin ); }
BEFORE="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)"
# STAGING IS A FULL-MODE ACT ONLY. --gates and --push must be able to run on a tree with nothing staged: the first
# version of this refusal fired in --gates mode and told a gate run to name the files it was committing. A check that refuses
# the mode that runs it is the same fault as a bound that cannot fire.
if [ "$MODE" = "full" ]; then
# NOBODY'S HALF-FINISHED WORK RIDES IN SOMEBODY ELSE'S COMMIT, AND THE SCRIPT NO LONGER DECIDES WHAT IS YOURS. It was "git add -A",
# then "git add -u": both still stage every other agent's partial edits in a tree nineteen agents share, and -u still sweeps a loose
# change into somebody else's commit under somebody else's message. The skinning agent hit exactly that tonight and had to choose between
# committing ungated and losing its own change into another agent's changeset. A tool that cannot tell whose change it is must not
# report success for a transaction it did not understand, so now the commit carries ONLY the paths this agent names:
#   bash scripts/commit.sh "msg" --paths=core/rail1.py,core/test_rail_arc.py     (repeatable; STUDIO_PATHS=... also works)
# or a pre-staged index (git add <paths> first, then no --paths). Anything else in the index REFUSES the commit and is named, because in
# a shared tree an extra staged path is somebody else's work and absorbing it is the fault, not the convenience.
if [ "${#PATHS[@]}" -gt 0 ]; then
  if ! "${G[@]}" add -- "${PATHS[@]}" 2>&1; then
    echo "COMMIT BLOCKED: 'git add' failed for the path(s) named for this commit. Nothing was committed." >&2
    exit 9
  fi
  _extra=""
  while read -r _p; do
    [ -z "$_p" ] && continue
    _ok=0
    for _a in "${PATHS[@]}"; do [ "$_a" = "$_p" ] && _ok=1; done
    [ "$_ok" = "0" ] && _extra="${_extra} ${_p}"
  done <<< "$(git -C "$ROOT" diff --cached --name-only)"
  if [ -n "$_extra" ]; then
    echo "COMMIT REFUSED: the index holds file(s) this commit did not name:${_extra}" >&2
    echo "In a shared tree an extra staged path is somebody else's work, and absorbing it publishes their half-finished change under your message. Nothing was committed. Unstage what is not yours (git restore --staged PATH) or name it too if it is yours (--paths=...)." >&2
    exit 9
  fi
else
  if [ -z "$(git -C "$ROOT" diff --cached --name-only)" ]; then
    echo "COMMIT REFUSED: no --paths were given and the index is empty, so this commit would have to guess which changes are yours. Nineteen agents share this tree; guessing is how one agent's work gets published under another agent's message. Nothing was committed." >&2
    echo "  bash scripts/commit.sh \"msg\" --paths=path/one.py,path/two.py    (or: git add <paths> first, then no --paths)" >&2
    echo "Tracked changes waiting in the tree, which are NOT necessarily yours:" >&2
    git -C "$ROOT" status --porcelain | head -20 | sed 's/^/  /' >&2
    exit 9
  fi
  echo "COMMITTING THE PRE-STAGED INDEX (no --paths named): $(git -C "$ROOT" diff --cached --name-only | grep -c . || true) file(s) already staged by this agent" >&2
fi
fi   # end: staging is a full-mode act only
_un="$(git -C "$ROOT" ls-files --others --exclude-standard)"
if [ -n "$_un" ]; then
  _un_n="$(printf '%s\n' "$_un" | grep -c . || true)"
  echo "NOT STAGED (untracked, NOT in this commit - 'git add <path>' first if it should be): ${_un_n} file(s)" >&2
  printf '%s\n' "$_un" | head -15 | sed 's/^/  /' >&2
  [ "$_un_n" -gt 15 ] && echo "  ... and $(( _un_n - 15 )) more" >&2
fi
if ! "${G[@]}" diff --cached --quiet -- docs/LOG.md; then
  "${G[@]}" reset -q -- docs/LOG.md
  echo "NOTE: docs/LOG.md changes NOT committed. Rule: nobody edits docs/LOG.md - append to your own LOG_<subject>.md at the repo root." >&2
fi
# A DEFAULT MESSAGE THAT NAMES WHAT IT SWEPT. Nineteen agents share one clone, so an unnamed commit sweeps whatever anyone else had
# uncommitted - five commits between 20:41 and 20:48 tonight carried my half-finished files inside "studio backup HHMM" and nobody
# could attribute them. The subject is NOT made mandatory (that would stop an agent in its last hour for bookkeeping); the default
# simply carries the file list, so an unnamed commit still says which files went out. Built AFTER the staging so the list is the
# commit's own contents, not the caller's guess.
if [ -z "$MSG" ]; then
  _files="$(git -C "$ROOT" diff --cached --name-only | head -40)"
  _n="$(printf '%s\n' "$_files" | grep -c . || true)"
  if [ "$_n" = "0" ]; then
    MSG="studio backup $(date +%H%M) (nothing staged)"
  else
    _shown="$(printf '%s\n' "$_files" | head -8 | tr '\n' ' ')"
    [ "$_n" -gt 8 ] && _shown="${_shown}(+$(( _n - 8 )) more)"
    MSG="studio backup $(date +%H%M): ${_n} files - ${_shown}"
  fi
  echo "DEFAULT MESSAGE (no subject given): $MSG" >&2
fi
if ! "${G[@]}" diff --cached --quiet -- scripts/pin_costs.json scripts/pin_state.json; then
  "${G[@]}" reset -q -- scripts/pin_costs.json scripts/pin_state.json
  echo "NOTE: the gate's own bookkeeping (scripts/pin_costs.json, scripts/pin_state.json) is NOT committed by this run. It stays on disk for pins.py to read and update. Committing it mid-sequence moves HEAD and makes the pin units that already ran look like they ran on a different tree." >&2
fi
# A DELETION MUST BE NAMED. On 2026-12-04 an agent's cleanup rm'd core/sheet1.py and core/test_sheet1.py - another agent's live
# files - and "git add -A" carried the deletion into its commit as a side effect. It was caught by reading the log for that path and
# restored byte-identical, but anything uncommitted in those files would have been gone. A deletion riding inside a commit is rare, is
# never intended at the moment it happens, and is unrecoverable when it takes uncommitted work with it: that is the profile for a hard
# stop, not a warning. Modifications and additions stay advisory; a deletion stops the commit unless each path is named.
#   bash scripts/commit.sh "msg" --allow-deletion=path/one.py --allow-deletion=path/two.py
_dels="$(git -C "$ROOT" diff --cached --name-status | awk '$1=="D"{print $2}')"
if [ -n "$_dels" ]; then
  _unallowed=""
  while read -r _p; do
    [ -z "$_p" ] && continue
    _ok=0
    for _a in ${ALLOW_DEL[@]+"${ALLOW_DEL[@]}"}; do [ "$_a" = "$_p" ] && _ok=1; done
    [ "$_ok" = "0" ] && _unallowed="${_unallowed} ${_p}"
  done <<< "$_dels"
  if [ -n "$_unallowed" ]; then
    echo "COMMIT BLOCKED: this commit DELETES file(s) that were not named on the command line:${_unallowed}" >&2
    echo "A deletion that rides inside a commit as a side effect is never intended at the moment it happens and is unrecoverable when it takes someone's uncommitted work with it. If the deletion is meant, name each path: bash scripts/commit.sh \"msg\" --allow-deletion=PATH (repeatable). Nothing was committed." >&2
    exit 9
  fi
fi

# WHAT WAS CARRIED ALONG. commit.sh stages the working tree (git add -A), which is the point of it and also how one agent's half-finished
# work gets published inside another agent's commit with a message that names neither. A deletion is now a hard stop; a modification is
# not unrecoverable, so this is a printed list and not a block. If the same file turns up carried along twice in a night, that is the
# evidence for making it a hard stop rather than the argument for it.
_staged_n="$(git -C "$ROOT" diff --cached --name-only | grep -c . || true)"
if [ "$_staged_n" != "0" ]; then
  if [ "${#PATHS[@]}" -gt 0 ]; then echo "STAGED IN THIS COMMIT: ${_staged_n} file(s), the ones named for this commit:" >&2; else echo "STAGED IN THIS COMMIT: ${_staged_n} file(s) from the pre-staged index:" >&2; fi
  git -C "$ROOT" diff --cached --name-status | head -15 | sed 's/^/  /' >&2
  [ "$_staged_n" -gt 15 ] && echo "  ... and $(( _staged_n - 15 )) more" >&2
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

# THE GATES RUN AS A SEQUENCE OF UNITS, EACH IN ITS OWN INVOCATION AND ITS OWN BOUND.
# Measured on this box tonight (nproc 1, shared by nineteen agents): mesh gate 46 s, seam pin 73 s, formcheck1 pin 69 s, the
# remaining scoped pins 34 s. One --gates call was 114 s of wall against a 118 s call window - a four-second margin on a box
# that swings 2.1x on the same binary is a coin flip with a green face on it. Splitting the pins alone was NOT enough: the mesh
# gate is 46 s, so 46 + 73 = 119 s > 118 s and the first invocation could not finish a single thing. The mesh gate is one unit
# among the others now. Nothing about it wants to be first; it is 46 s and it is one unit.
#
# RESUMABLE, KEYED ON THE TREE AND NOT ON THE COST. .git/pin_units_state remembers which units have run ON THIS TREE
# (tree_stamp() = HEAD plus the hash of the working tree's status). A unit that already ran is never re-run, so a budget that
# expires mid-set costs nothing already done. A measured cost that moves between runs - and it does, the box swings - must not
# invalidate a completed unit: re-running finished work spends the budget it exists to save.
_units="${STUDIO_PIN_UNITS:-3}"
_budget="${STUDIO_GATE_BUDGET:-85}"
_window="${STUDIO_WINDOW:-118}"
# THE ESCAPE EXISTS AND IT IS LOUD, the same shape as --allow-drift. A unit that cannot report a verdict inside one window is
# refused by default; running it anyway is a deliberate, printed act, and what it produces if the bound kills it is UNOBSERVED
# (exit 7), never red. Without an escape the refusal would block every push in the repo until somebody splits a pin at 2 a.m.
if [ "${STUDIO_ALLOW_OVERSIZE:-}" = "1" ]; then
  echo "OVERSIZE UNITS ALLOWED (STUDIO_ALLOW_OVERSIZE=1). THIS BYPASS TURNS OFF EXACTLY ONE GUARD: the WINDOW guard (a unit priced over 70 per cent of the ${_window:-118} s window). It does NOT turn off the BOUND guard (STUDIO_PIN_BOUND=${PIN_BOUND} s, which kills a unit that runs too long), the ceiling, the floor rule or the never-ran rule. A unit whose worst case exceeds the bound will be KILLED, and a killed bound is UNOBSERVED (exit 7), not red. If the run still refuses, the refusal names the guard that produced it and it is not this one." >&2
  _window="1000"
fi
_pin_scope_arg="--scope ${STUDIO_PINS_SCOPE_REF:-origin/main}"
[ "${STUDIO_PINS_SCOPE:-}" = "all" ] && _pin_scope_arg=""
# STUDIO_PINS_SCOPE_REF names the base the scope is measured against (default origin/main). It exists so a gate can be proved on a
# diff that is KNOWN to touch one pin, instead of on whatever origin happens to be: proving a gate on an empty diff proves the
# plumbing and nothing about the work.
# THE STATE LIVES IN THE GIT DIR, NOT IN "$ROOT/.git". In a linked worktree "$ROOT/.git" is a FILE, so every write and read of the
# state went to a path that cannot exist: the file was never created, the skip check always said "not done", and a gate run from a
# worktree would re-run every unit forever while reporting itself as resumable. --absolute-git-dir is the one answer that is right
# in a clone and in a worktree both.
_gitdir="$(git -C "$ROOT" rev-parse --absolute-git-dir 2>/dev/null || printf '%s' "$ROOT/.git")"
_state="$_gitdir/pin_units_state"
_mesh_cost_file="$_gitdir/mesh_cost"
# FROZEN PLAN, BEFORE ANY PLANNING. While a state is valid for this tree, the plan must be the one the state was started with:
# the cost snapshot AND the unit count (a re-cut raised 11 to 12 on the first invocation and the second invocation planned 11 from
# the rewritten live costs, so the same unit names held different files and every record was rightly invalid).
_cost_snap="$_gitdir/pin_costs_plan_snapshot"
_units_frozen="$_gitdir/pin_units_frozen"
if [ -s "$_state" ] && [ "$(head -1 "$_state")" = "$(tree_stamp)" ] && [ -s "$_cost_snap" ] && [ -s "$_units_frozen" ]; then
  export STUDIO_PIN_COSTS_PLAN="$_cost_snap"; _units="$(cat "$_units_frozen")"
fi
_seq=""
[ -f "$ROOT/scripts/gate.py" ] && _seq="mesh"
if [ "${STUDIO_PINS:-on}" != "off" ] && [ -f "$ROOT/scripts/pins.py" ]; then
  for _i in $(seq 1 "$_units"); do _seq="$_seq pin$_i"; done
fi
# ESTIMATES, because a budget that only counts what has already been spent buys the next unit blind: mesh 46 s + the seam unit
# 73 s = 119 s is exactly how the first attempt died. Each unit's estimate comes from a measurement, not from a constant:
# the pins from 'pins.py --plan' (which reads pin_costs.json, written by every run) and the mesh gate from .git/mesh_cost,
# written by the last run that measured it. An unmeasured mesh gate falls back to 50 s and SAYS SO, so a stale default can
# never pass itself off as a measurement.
declare -A _est=()
declare -A _measure=()     # units the plan has NO estimate for: associative, so ${_measure[pin3]:-} is a key and not arithmetic
# THE TOOL DOES THE ARITHMETIC, SO AN AGENT DOES NOT HAVE TO KNOW A VARIABLE EXISTS. If any unit comes back priced over the
# admission limit, the plan is re-cut with more units and re-priced - up to three doublings, 12 units - and the raise is printed.
# Before this, the only answer to "unit 1 is 447 s" was a message telling whoever was blocked to discover STUDIO_PIN_UNITS; two
# agents spent twenty minutes on a gate that could have re-cut itself. What is NOT automatic is the ceiling: a set that is over it
# refuses, because that one needs a person to decide which pin goes.
_units_wanted="$_units"
_raise=0
while : ; do
  _plan="$(cd "$ROOT" && STUDIO_WINDOW="$_window" timeout 20 python3 scripts/pins.py --plan $_pin_scope_arg --of "$_units_wanted" 2>&1)"
  unset _est 2>/dev/null; declare -A _est=()
  _measure=()
  while read -r _gl; do
    case "$_gl" in
      group\ [0-9]*)
        # 'group 1/3  73 s  test_slab1_seam.py' - the plan's own line, parsed by field. A parse that yields nothing must SAY so
        # rather than fall through to the default: on the first run of this loop it silently made every unit look like 30 s, and an
        # estimate that is a constant while the units are not is the same fault as a bound set from an assumption.
        _gk="$(printf '%s' "$_gl" | awk '{split($2,a,"/"); print a[1]}')"
        _ge="$(printf '%s' "$_gl" | awk '{print $3}')"
        case "$_ge" in ''|*[!0-9]*) _ge="" ;; esac
        [ -n "$_gk" ] && [ -n "$_ge" ] && _est["pin$_gk"]="$_ge"
        ;;
      MEASURE\ unit\ [0-9]*)
        # 'MEASURE unit 3  no price: a.py, b.py' - the plan has NO estimate for this unit because nothing in it has ever been
        # measured in this clone. It must not fall through to the 30 s default: 30 is a price, and this unit has none.
        _mk="$(printf '%s' "$_gl" | awk '{print $3}')"
        case "$_mk" in ''|*[!0-9]*) ;; *) _measure["pin$_mk"]=1 ;; esac
        ;;
    esac
  done <<< "$_plan"
  # THE PLAN'S OWN ARITHMETIC, SHOWN: the ceiling line and the per-pin costs are the numbers the refusals below quote, so an agent
  # reads them instead of inferring them from a refusal message.
  # THE SCOPE'S MEMBERS ARE FORWARDED, NOT JUST ITS COUNT. pins.py names every pin in scope with the reason it is in; this filter
  # used to keep only CEILING/COSTS, so the names were computed and then swallowed by the caller - the same fault as printing a count
  # nobody can check, one layer up.
  printf '%s\n' "$_plan" | grep -E '^(CEILING|COSTS|UNPRICED|CAP ON MEASURE UNITS|MEASURE|  [0-9]|SCOPE |  IN SCOPE|  OUT OF SCOPE)' >&2 || true
  case "$_plan" in
    *"REFUSED: THE SET IS OVER ITS CEILING"*)
      printf '%s\n' "$_plan" | grep -E '^REFUSED: THE SET' >&2
      echo "GATE REFUSED BEFORE RUNNING (exit 8): the pin set is over its CEILING. This is not a red and nothing was measured. A pin is admitted only if the gate still fits, so shrink or remove one rather than raising the ceiling; the costs above are ordered so the decision is one line." >&2
      exit 8 ;;
  esac
  _worst=0; _worst_u=""
  for _u in $(seq 1 "$_units_wanted"); do
    _e="${_est[pin$_u]:-0}"
    [ "$_e" -gt "$_worst" ] && { _worst="$_e"; _worst_u="pin$_u"; }
  done
  _admit=$(( _window * 7 / 10 ))
  if [ "$_worst" -le "$_admit" ] || [ "$_raise" -ge 3 ] || [ "${STUDIO_PINS:-on}" = "off" ]; then break; fi
  _new=$(( _units_wanted * 2 )); [ "$_new" -gt 12 ] && _new=12
  if [ "$_new" -le "$_units_wanted" ]; then break; fi
  echo "UNITS RAISED: ${_worst_u} came back priced at ${_worst} s against a ${_window} s window (admission limit ${_admit} s), so the plan was re-cut from ${_units_wanted} to ${_new} units and re-priced." >&2
  _units_wanted="$_new"; _raise=$(( _raise + 1 ))
done
if [ "$_units_wanted" != "$_units" ]; then
  _units="$_units_wanted"
  _seq=""
  [ -f "$ROOT/scripts/gate.py" ] && _seq="mesh"
  if [ "${STUDIO_PINS:-on}" != "off" ] && [ -f "$ROOT/scripts/pins.py" ]; then for _i in $(seq 1 "$_units"); do _seq="$_seq pin$_i"; done; fi
fi
# A FLOOR IS NOT AN ESTIMATE. 'FLOOR unit 1 pin core/test_formcheck1.py at_least 100 load 0.96 kills 1' says this unit's price
# came from a bound a run was KILLED at, not from a measurement. The 30 per cent guard has nothing to compare in that case: the
# refusal it would produce is the one that made the gate unpassable (a killed 100 s bound refused the 41.5 s pin it came from).
declare -A _floor_kills=()
while read -r _fl_l; do
  case "$_fl_l" in
    FLOOR\ unit\ [0-9]*)
      _fk="$(printf '%s' "$_fl_l" | awk '{print $3}')"
      _fp="$(printf '%s' "$_fl_l" | awk '{print $5}')"
      _fa="$(printf '%s' "$_fl_l" | awk '{print $7}')"
      _fn="$(printf '%s' "$_fl_l" | awk '{print $11}')"
      [ -n "$_fk" ] && _floor_kills["pin$_fk"]="${_fn:-1}|${_fp}|${_fa}"
      ;;
  esac
done <<< "$_plan"
case "$_plan" in *REFUSED*) printf '%s\n' "$_plan" | grep REFUSED >&2 ;; esac
_plan_units=0
for _u in $_seq; do case "$_u" in pin*) [ -n "${_est[$_u]:-}" ] && _plan_units=$(( _plan_units + 1 ));; esac; done
[ "$_plan_units" = "0" ] && [ "${#_measure[@]}" = "0" ] && [ "${STUDIO_PINS:-on}" != "off" ] && echo "NOTE: 'pins.py --plan --of ${_units}' produced no per-unit estimates, so every pin unit is counted as 30 s. The budget is then a guess and the guard below cannot refuse anything." >&2
[ "${#_measure[@]}" -gt 0 ] && echo "MEASURE UNIT(S): ${!_measure[*]} have NO price - nothing in them has been measured in this clone, so no estimate is counted for them and none is invented (30 s is not used). Each runs to be measured and is not budgeted; the next plan prices its pins from the rows that run writes." >&2
if [ -s "$_mesh_cost_file" ]; then
  _est["mesh"]="$(cat "$_mesh_cost_file")"
else
  _est["mesh"]="50"
  echo "NOTE: the mesh gate has no measured cost yet (.git/mesh_cost absent), so the budget counts it as 50 s. That is a default, not a measurement." >&2
fi
_est_of() { printf '%s' "${_est[$1]:-30}"; }
# THE BUDGET MUST HOLD THE HEAVIEST UNIT PLUS WHATEVER RUNS BEFORE IT. It did not: on this box mesh is ~20-35 s and pin1 ~40-70 s, so an
# 85 s budget could never reach pin1 in one invocation and the gate completed only across two - which makes completion depend on how
# many times the gate was invoked, and the natural behaviour under time pressure is to run it twice, see green on the second and never
# notice the first skipped a unit. Sized here from the estimates that were just parsed, and PRINTED beside them, so the mismatch is
# visible before a run rather than after one.
_max_u=0; _max_name=""
for _u in $_seq; do
  [ -n "${_measure[$_u]:-}" ] && continue       # a MEASURE unit has no estimate to be the heaviest, and is not budgeted
  _e="$(_est_of "$_u")"
  [ "$_e" -gt "$_max_u" ] && { _max_u="$_e"; _max_name="$_u"; }
done
_need=$(( _max_u + ${_est[mesh]:-0} ))
# A BUDGET THE CALLER SET IS NOT THIS SCRIPT'S TO RAISE. It was: STUDIO_GATE_BUDGET=35 came back as ~110 s, so an agent that had
# sized the budget to the call window it actually had got a number it never asked for, ran past the window and lost the units it had
# already paid for. The raise is for the DEFAULT only; an explicit budget is honoured and the script stops before a unit it cannot
# reach, saying which one.
if [ "$_budget" -lt "$_need" ] && [ -z "${STUDIO_GATE_BUDGET:-}" ]; then
  _old_budget="$_budget"
  _budget=$(( _need + _need / 10 ))
  echo "BUDGET RAISED from ${_old_budget} s to ${_budget} s: the heaviest unit is ${_max_name} at ~${_max_u} s and mesh is ~${_est[mesh]:-0} s, so a budget of ${_old_budget} s could not reach ${_max_name} in one invocation. A gate whose completion depends on how many times it was invoked is a gate that reports green on the second run over a unit the first one skipped." >&2
elif [ "$_budget" -lt "$_need" ]; then
  echo "BUDGET KEPT AT ${_budget} s (you set STUDIO_GATE_BUDGET, so it is not raised): the heaviest unit is ${_max_name} at ~${_max_u} s and mesh is ~${_est[mesh]:-0} s, so this invocation cannot reach ${_max_name}. It runs what fits, stops before the unit it cannot finish, and prints UNOBSERVED for the rest; run --gates again and it resumes there." >&2
fi
echo "BUDGET ${_budget} s; heaviest single unit ${_max_name} ~${_max_u} s; mesh ~${_est[mesh]:-0} s; $([ "$_budget" -ge "$_need" ] && echo 'the budget is sized to reach the heaviest unit in one invocation.' || echo "the budget CANNOT reach ${_max_name} in one invocation: this run stops before it and --gates resumes there.")" >&2
# WHAT A UNIT EXECUTED IS PART OF ITS VERDICT. The state file holds one line per unit that ran: name, files, assertions. "rc=0 in
# 0 s" was printed for a unit whose pins were all out of scope - a green line over work that never happened. The counts travel
# with the unit, so the completion line can state what the set actually looked at, across every invocation and not just this one.
. "$ROOT/scripts/gate_state.sh"
# _done_p UNIT STATE: a record counts only if its file-set fingerprint equals the unit's CURRENT one (see scripts/gate_state.sh).
_done_p() { gs_done "$1" "$2" "$(gs_fp "$1" "$_fp_plan")"; }
# THE PLAN THE FINGERPRINTS READ IS FROZEN FOR THE LIFE OF THE STATE. The snapshot of the cost file is taken when the state is
# (re)started for a tree; every plan in this gate reads it (STUDIO_PIN_COSTS_PLAN), so units keep the file sets they were named
# with while the live file keeps being rewritten by measurement.
_fp_plan="$(cd "$ROOT" && STUDIO_WINDOW="$_window" timeout 20 python3 scripts/pins.py --plan $_pin_scope_arg --of "$_units" 2>&1)"
_did_p()  { awk -v u="$1" 'NR>1 && $1==u {printf "%s files, %s assertions", $2, $3; if (($5+0)>0) printf ", %s of them SERVED FROM CACHE", $5}' "$2"; }
_sum_pin(){ awk -v c="$1" 'NR>1 && $1 ~ /^pin/ {s+=$c} END{print s+0}' "$2"; }

if [ "$MODE" = "push" ]; then
  echo "PUSH MODE (--push): THE GATES ARE NOT RUN BY THIS CALL. Run 'bash scripts/commit.sh --gates' first and print its output." >&2
  # A PARTIAL SET REFUSES THE PUSH BY NAME. The stamp is only written on a complete set, so an incomplete run already could not
  # push - but it refused with a DRIFT message, which says the tree moved and not that units never ran. Those are different
  # facts and the reader acts differently on each.
  if [ -s "$_state" ] && [ "$(head -1 "$_state")" = "$(tree_stamp)" ]; then
    _miss=""
    for _u in $_seq; do _done_p "$_u" "$_state" || _miss="$_miss $_u"; done
    if [ -n "$_miss" ]; then
      echo "PUSH REFUSED: --gates has not finished on this tree. Unit(s)$_miss have not run at all - this is not a red, it is a gate that never looked. Run: bash scripts/commit.sh --gates (it resumes at the first unit that has not run)." >&2
      exit 8
    fi
  fi
fi

if [ "$MODE" != "push" ] && [ -n "$_seq" ]; then
  _t_gates_start=$(date +%s)
  _ts="$(tree_stamp)"
  if [ ! -s "$_state" ] || [ "$(head -1 "$_state")" != "$_ts" ]; then
    printf '%s\n' "$_ts" > "$_state"
    cp "$_gitdir/pin_costs.json" "$_cost_snap" 2>/dev/null && export STUDIO_PIN_COSTS_PLAN="$_cost_snap"
    printf '%s\n' "$_units" > "$_units_frozen"
    _fp_plan="$(cd "$ROOT" && STUDIO_WINDOW="$_window" timeout 20 python3 scripts/pins.py --plan $_pin_scope_arg --of "$_units" 2>&1)"
  fi
  _estline=""
  for _u in $_seq; do
    if [ -n "${_measure[$_u]:-}" ]; then _estline="${_estline} ${_u}~?s(MEASURE)"; else _estline="${_estline} ${_u}~$(_est_of "$_u")s"; fi
  done
  if [ "${#PATHS[@]}" -gt 0 ]; then echo "PATHS NAMED (the commit carries only these): ${PATHS[*]}" >&2; fi
echo "RE-CUT PATH: ${_raise} re-cut(s) this run; the path has only been seen to fire when that number is above zero." >&2
echo "GATE UNITS:${_estline} (budget ${_budget}s, window ${_window}s, estimates from measurement). Each runs in its own invocation; a unit that has already run on tree $(printf '%s' "$_ts" | cut -c1-8) is skipped." >&2
  _gate_out=""; _pin_out=""; _failed=""; _report=""
  # EACH UNIT REPORTS THE MOMENT IT FINISHES. The report used to be printed once, after the loop, so a run killed from outside
  # (a call window, a wrapper timeout) printed nothing about the units that HAD run: "I did not look" and "I looked" read the same.
  _rep() { _report="${_report}$1"$'\n'; printf '%s\n' "$1" >&2; }
  for _u in $_seq; do
    if _done_p "$_u" "$_state"; then
      _rep "unit ${_u}: already ran on this tree (not re-run) - $(_did_p "$_u" "$_state")"
      continue
    fi
    _e="$(_est_of "$_u")"
    # THE SAME 30 PER CENT RULE THE PIN UNITS GET, APPLIED TO THE MESH GATE. A unit whose estimated cost is within 30 per cent of
    # the window cannot report its own verdict inside the window that runs it, so it is refused before it starts rather than
    # killed mid-way and reported as a red. Mesh has never been refused this way: 46 s against 82 s. It is a guard that has not
    # fired, which is a hypothesis - but the alternative is a rule that only exists for the units that happen to live in pins.py.
    if [ -n "${_measure[$_u]:-}" ]; then
      echo "MEASURE unit ${_u}: NO PRICE. Nothing in it has been measured in this clone, so the 30 per cent rule has nothing to compare and it is not budgeted: it runs to BE measured, inside the ${PIN_BOUND}s pin bound. Each pin that returns writes its cost row, and the next plan prices it from that measurement instead of an unknown." >&2
    elif [ -n "${_floor_kills[$_u]:-}" ]; then
      _fv="${_floor_kills[$_u]}"; _kk="${_fv%%|*}"; _rest="${_fv#*|}"; _pk="${_rest%%|*}"; _fa="${_rest#*|}"
      if [ "${_kk:-1}" -lt 2 ]; then
        echo "RE-MEASURE (not a refusal): unit ${_u} is priced by a FLOOR, not a measurement - ${_pk} was killed at ${_fa} s, and a floor is a lower bound. The 30 per cent rule has nothing to compare against it, so this unit runs: the pin is alone in it, the bound is ${PIN_BOUND}s, and what it measures replaces the floor." >&2
      else
        echo "REFUSED: unit ${_u} holds ${_pk}, whose only record is a floor and which has now been killed at its bound ${_kk} time(s). Two runs at the bound have both died, so the number is not the fault: the PIN has to be split. Nothing about it was measured - this is a refusal, not a red." >&2
        exit 8
      fi
    elif [ "$_e" -gt "$(( _window * 7 / 10 ))" ]; then
      _solo_note=""
      case "$_plan" in *"group $(( ${_u#pin} ))/"*) _cnt="$(printf '%s\n' "$_plan" | awk -v k="${_u#pin}" '$2 ~ "^"k"/" {n=split($0,a,","); print n}')"; [ "$_cnt" = "1" ] && _solo_note=" This unit is a SINGLE pin: --of cannot split it any further, so the PIN itself has to be split - it can never report a verdict inside one window at this cost." ;; esac
      echo "REFUSED BY THE WINDOW GUARD: unit ${_u} is annotated at ~${_e} s against a ${_window} s window - within 30 per cent, so it cannot report its own verdict inside the window that runs it. Split it rather than raising the bound.${_solo_note} The loud escape, if it must run anyway: STUDIO_ALLOW_OVERSIZE=1 (a bound that then kills it is exit 7, UNOBSERVED, not red)." >&2
      exit 8
    fi
    _eb="$_e"
    # A RE-MEASURE IS NOT BUDGETED. A floor unit is priced at its bound (100 s) against an 85 s budget, so the budget would stop the
    # sequence before the one unit that can turn the floor into a number - and stop it again on every rerun, forever. The budget is a
    # stopping heuristic, not a bound: what actually bounds this unit is PIN_BOUND.
    { [ -n "${_floor_kills[$_u]:-}" ] || [ -n "${_measure[$_u]:-}" ]; } && _eb=0
    if [ $(( $(date +%s) - _t_gates_start + _eb )) -gt "$_budget" ]; then
      echo "GATE UNITS: ${_budget}s budget cannot hold unit ${_u} (~${_e} s) after $(( $(date +%s) - _t_gates_start ))s spent. Stopping here and keeping the units that ran; run --gates again - it resumes at ${_u}." >&2
      break
    fi
    _rc=0; _t_u=$(date +%s); _o=""
    _load_u0="$(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo '?')"
    case "$_u" in
      mesh)
        _o="$(cd "$ROOT" && timeout "$GATE_BOUND" python3 scripts/gate.py --check --no-blobs 2>&1)" || _rc=$?
        _gate_out="$_o"
        ;;
      pin*)
        _o="$(cd "$ROOT" && STUDIO_WINDOW="$_window" timeout "$PIN_BOUND" python3 scripts/pins.py --check $_pin_scope_arg --group "${_u#pin}" --of "$_units" 2>&1)" || _rc=$?
        _pin_out="${_pin_out}${_o}"$'\n'
        ;;
    esac
    _took=$(( $(date +%s) - _t_u ))
    _load_u1="$(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo '?')"
    if [ -n "${_measure[$_u]:-}" ]; then
      _rep "unit ${_u}: rc=${_rc} ${_took}s (MEASURE unit: no estimate existed, this run is the measurement; load ${_load_u0} at start, ${_load_u1} at end, nproc $(nproc 2>/dev/null || echo '?'))"
    else
      _rep "unit ${_u}: rc=${_rc} ${_took}s (estimated ~${_e} s, load ${_load_u0} at start, ${_load_u1} at end, nproc $(nproc 2>/dev/null || echo '?'))"
    fi
    _f="$(printf '%s\n' "$_o" | sed -n 's/.*ALL OK, \([0-9]*\) FILES.*/\1/p' | tail -1)"
    # THE ASSERTION COUNT IS NOT NEXT TO THE FILE COUNT. The line reads 'ALL OK, 3 FILES IN SCOPE, 21 SKIPPED BY SCOPE, 0 EXPECTED
    # RED, 12 ASSERTIONS EXECUTED, ...', so an extraction anchored on 'FILES, <n> ASSERTIONS' matches nothing and returns 0 - and a
    # run that executed twelve assertions reported "0 assertions executed". An impossible zero is the instrument talking about
    # itself: the anchor has to be the words next to the number, not the number's usual neighbour.
    _a="$(printf '%s\n' "$_o" | sed -n 's/.*, \([0-9]*\) ASSERTIONS EXECUTED.*/\1/p' | tail -1)"
    [ -z "$_f" ] && _f=0; [ -z "$_a" ] && _a=0
    # A CACHE-SERVED UNIT EXECUTED NOTHING AND LOOKED AT EVERYTHING. Its pins are byte-identical to their green runs, so pins.py
    # executes 0 assertions and prints "N pin(s) SERVED FROM CACHE, NOT RUN NOW (M assertions from their green runs)". Without M the
    # record read "7 files, 0 assertions", gs_done refused it forever, and the gate ran the same unit twice in 7 s and reported
    # GATES INCOMPLETE naming it, with nothing in the output saying the cache was why. M is recorded in its own field and counted.
    _sv="$(printf '%s\n' "$_o" | sed -n 's/.*NOT RUN NOW (\([0-9]*\) assertions.*/\1/p' | tail -1)"
    [ -z "$_sv" ] && _sv=0
    # THE COUNTS ARE PART OF A VERDICT, SO ONLY A UNIT THAT RETURNED ONE GETS THEM. A killed unit has no count: printing
    # "0 files, 0 assertions executed" for it reads as a measured zero, which is the same false-green as a gate that reports its
    # own silence. A killed unit says so and says nothing about what it looked at.
    _svnote=""
    [ "$_sv" -gt 0 ] && _svnote=", ${_sv} assertions SERVED FROM CACHE (counted: those are the pins' own green runs, and every input byte was identical)"
    case "$_u" in pin*) [ "$_rc" = "0" ] && _rep "unit ${_u}: ${_f} files, ${_a} assertions executed${_svnote}" ;; esac
    if [ "$_rc" = "0" ]; then
      printf '%s %s %s %s %s\n' "$_u" "$_f" "$_a" "$(gs_fp "$_u" "$_fp_plan")" "$_sv" >> "$_state"
      [ "$_u" = "mesh" ] && printf '%s\n' "$_took" > "$_mesh_cost_file"
    else
      _failed="$_u"; break
    fi
  done
  # (units were already printed as they finished by _rep)
  _missing=""
  for _u in $_seq; do _done_p "$_u" "$_state" || _missing="$_missing $_u"; done
  if [ -n "$_failed" ]; then
    if [ "$_failed" = "mesh" ]; then
      printf '%s\n' "$_gate_out" | tail -8 >&2
      echo "PUSH BLOCKED BY scripts/gate.py (exit 5, or its ${GATE_BOUND}s bound expired). Fix the NEW open array(s) above, or if the defect is expected and owned, record it with: python3 scripts/gate.py --record" >&2
      exit 5
    fi
    if [ "$_rc" = "8" ]; then
      printf '%s\n' "$_pin_out" | tail -4 >&2
      echo "PUSH BLOCKED: unit ${_failed} was REFUSED before it ran (exit 8) because it cannot report a verdict inside one window. Nothing about its pins was measured - this is a refusal, not a red. Re-plan with more units: STUDIO_PIN_UNITS=$(( _units * 2 )) bash scripts/commit.sh --gates   If the unit is a single pin, more units cannot split it and the PIN itself must be split; running it anyway is the loud escape: STUDIO_ALLOW_OVERSIZE=1 bash scripts/commit.sh --gates (a bound that then kills it is exit 7, UNOBSERVED, not red)." >&2
      exit 8
    fi
    if [ "$_rc" = "7" ] || [ "$_rc" = "124" ]; then
      printf '%s\n' "$_pin_out" | tail -4 >&2
      # THE KILL TEACHES THE PLANNER. Recording the bound it exceeded as a LOWER BOUND on the cost is what makes the next plan
      # refuse this unit instead of killing it again. Without it the planner keeps reading a stale 73 s and keeps killing a unit
      # that costs more than 100 s on this box, and a kill reported as red teaches every reader the wrong lesson.
      STUDIO_WINDOW="$_window" python3 scripts/pins.py --note-timeout --group "${_failed#pin}" --of "$_units" --seconds "$PIN_BOUND" >&2 || true
      # BOUND EXCEEDED UNDER LOAD vs A SLOW UNIT (parent, 08:45): both numbers are named so a reader can tell a busy box from a slow
      # unit. This only RECORDS the load; the bound does not scale with it (a second question, deliberately not implemented).
      echo "UNIT ${_failed} BOUND EXCEEDED (${PIN_BOUND} s bound, ran ${_took} s, estimated ~${_e} s) with the box at load ${_load_u0} at start and ${_load_u1} at the kill, nproc $(nproc 2>/dev/null || echo '?'). Compare ${_took} s against the estimate and the load against nproc: a unit far past its estimate on a quiet box is slow; one near its estimate times the swing on a loaded box is a busy box. The gate does not decide which; the numbers are here so a reader can." >&2
      echo "PUSH BLOCKED BY A TIMEOUT (exit ${_rc}), NOT BY A WRONG NUMBER. Nothing about the timed-out file(s) above was measured; the box is shared (nproc $(nproc 2>/dev/null || echo '?'), load $(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo '?')). Re-run that unit alone - 'python3 scripts/pins.py --check --group ${_failed#pin} --of ${_units}' - and push when it is green." >&2
      exit 7
    fi
    echo "$_pin_out" >&2
    # WHICH FILE: a bound that expires must say where it got to. pins.py flushes per file, so the tail of its output names the file
    # it was in when the clock ran out - "it printed nothing" and "it hung" must never be the same observation.
    printf '%s\n' "$_pin_out" | tail -4 >&2
    echo "PUSH BLOCKED BY scripts/pins.py (exit 6). Either a red test refuses the push - fix it, register it in expected_red.txt if it is red on purpose, or if the pin is out of date update it in the same commit and run: python3 scripts/pins.py --record - OR its ${PIN_BOUND}s bound expired, in which case the last file line above is where it was." >&2
    exit 6
  fi
  if [ -n "$_missing" ]; then
    [ -n "$_pin_out" ] && printf '%s\n' "$_pin_out" | grep -E '^ALL OK|^GROUP' | tail -2
    [ -n "$_gate_out" ] && printf '%s\n' "$_gate_out" | tail -2
    echo "GATES INCOMPLETE: unit(s)${_missing} have not run on this tree - they did not run at all, which is not the same as red. Run --gates again and it resumes at the first of them; --push refuses until every unit has run, because the stamp is only written on a complete set." >&2
    exit 0
  fi
  _files_all="$(_sum_pin 2 "$_state")"; _ass_all="$(_sum_pin 3 "$_state")"; _sv_all="$(_sum_pin 5 "$_state")"
  _sv_sentence=""
  [ "${_sv_all:-0}" -gt 0 ] && _sv_sentence=" and counted ${_sv_all} more assertions from pins SERVED FROM CACHE (not executed now: their byte-identical green runs are the record, and the unit lines name them)"
  [ -n "$_gate_out" ] && printf '%s\n' "$_gate_out" | tail -2
  printf '%s\n' "$_fp_plan" | grep -E '^CAP ON MEASURE UNITS' >&2 || true
  echo "GATES COMPLETE on tree $(printf '%s' "$_ts" | cut -c1-8): units ${_seq} all green; the pin units covered ${_files_all} files (pins served from cache are named in the unit lines above, not run now) and executed ${_ass_all} assertions now${_sv_sentence}, across every invocation on this tree."
  if [ "$_files_all" = "0" ]; then
    echo "GATES COMPLETE (SCOPE EMPTY): every pin was out of scope for this diff, so the pins looked at nothing. That is a fact about the diff, not a pass - STUDIO_PINS_SCOPE=all runs the whole set." >&2
  fi
  [ -n "$_pin_out" ] && printf '%s\n' "$_pin_out" | tail -1
fi

# A BYPASS MUST NOT BE IDENTICAL TO A GATE IN THE RECORD. STUDIO_PINS=off printed one line to a terminal and left nothing in the
# commit, and in --push mode it printed NOTHING AT ALL - the gates block above is skipped when the mode is push, so the note lived
# in the one path a bypassing agent does not take. A bypassed push was therefore indistinguishable from a gated one to anyone
# reading the log afterwards, and the agent that took it had to say so in prose for it to exist at all.
# The plan executes nothing (it reads the cost table and the diff), so the bypass now ENUMERATES what it skipped: every unit and
# every pin in it, on stderr AND in the commit body. Warning only, exit code unchanged - a record, not a block.
BYPASS_NOTE=""
if [ "${STUDIO_PINS:-on}" = "off" ]; then
  _bp_plan="$(cd "$ROOT" && STUDIO_WINDOW=118 timeout 20 python3 scripts/pins.py --plan --of "${_units:-3}" 2>&1)"
  _bp_rc=$?
  _bp_body="PIN GATE BYPASSED (STUDIO_PINS=off): no pin unit ran for this commit."
  if [ "$_bp_rc" = "0" ] && printf '%s\n' "$_bp_plan" | grep -q '^group '; then
    _bp_body="${_bp_body}"$'\n'"$(printf '%s\n' "$_bp_plan" | awk '$1=="group"{split($2,a,"/"); printf "DID NOT RUN: unit pin%s (~%s s):", a[1], $3; for(i=5;i<=NF;i++) printf " %s", $i; printf "\n"}')"
  else
    _bp_body="${_bp_body}"$'\n'"DID NOT RUN: the whole pin set (the plan itself failed: $(printf '%s' "$_bp_plan" | head -1))"
  fi
  printf '%s\n' "$_bp_body" >&2
  if [ "${COMMITTED:-0}" = "1" ]; then
    if "${G[@]}" commit -q --amend -m "$MSG" -m "$_bp_body"; then
      echo "RECORDED: the bypass is in the commit body at $(git -C "$ROOT" rev-parse --short HEAD), not only in this terminal." >&2
    else
      echo "WARNING: the commit body could NOT be amended with the bypass record. The bypass exists in this terminal only." >&2
    fi
  else
    echo "NOTE: this run made no commit, so no commit body carries the bypass. It is in this terminal and in the push line." >&2
  fi
  BYPASS_NOTE=" [PINS BYPASSED: STUDIO_PINS=off, no pin unit ran, see the commit body]"
fi

# THE STAMP: what the gates were run on. --push refuses when the tree has moved since, because a gate that ran on a different tree
# is a gate that ran on nothing. The escape exists (--allow-drift) and it is RECORDED in the push line, rather than impossible.

if [ "$MODE" = "gates" ]; then
  tree_stamp > "$STAMP"
  git -C "$ROOT" rev-parse HEAD > "$STAMP_REF"
  patch_id_now "$ROOT" "$BRANCH" > "$STAMP_PATCH"
  # THE GATE'S OWN STAMP IS NOT A GIT OBJECT. tree_stamp() is HEAD plus a hash of the working tree's status, which is right for the
  # resume keys and useless to a reader trying to match "which content was gated" to a checkout. Print git's TREE ID beside it: that is
  # the object you can check out, and it is the one another agent can compare against.
  echo "GATES DONE (--gates): nothing was pushed. Stamp $(cut -c1-8 "$STAMP") written (this clone's HEAD+status hash). GATED TREE: git tree $(git -C "$ROOT" rev-parse 'HEAD^{tree}' | cut -c1-12) at commit $(git -C "$ROOT" rev-parse --short HEAD). GATED PATCH-ID: $(cut -c1-12 "$STAMP_PATCH") (the content, which survives a rebase; compare this, not the tree). Push it with: bash scripts/commit.sh --push"
  exit 0
fi
if [ "$MODE" = "push" ] && [ -s "$STAMP" ]; then
  _was="$(cat "$STAMP")"; _now="$(tree_stamp)"
  if [ "$_was" != "$_now" ]; then
    # A REBASE IS NOT DRIFT. The stamp moved, but if the patch-id of the change is the same, the content that was gated is the
    # content being pushed and only the base under it moved. Checked here rather than left to a person comparing tree ids.
    _pid_was="$(cat "$STAMP_PATCH" 2>/dev/null | tr -d '[:space:]')"
    _pid_now="$(patch_id_now "$ROOT" "$BRANCH" | tr -d '[:space:]')"
    if [ -n "$_pid_was" ] && [ "$_pid_was" = "$_pid_now" ]; then
      echo "DRIFT IS A REBASE: stamp $(printf '%s' "$_was" | cut -c1-8) -> $(printf '%s' "$_now" | cut -c1-8), and the PATCH-ID is unchanged ($(printf '%s' "$_pid_was" | cut -c1-12)): the content gated is the content being pushed, only the base under it moved." >&2
      DRIFT_NOTE=" [REBASED: gated $(printf '%s' "$_was" | cut -c1-8), pushed $(printf '%s' "$_now" | cut -c1-8), SAME PATCH-ID $(printf '%s' "$_pid_was" | cut -c1-12)]"
    elif [ -n "$ALLOW_DRIFT" ]; then
      echo "DRIFT ALLOWED (--allow-drift): the gates ran on $(printf '%s' "$_was" | cut -c1-8), the tree is now $(printf '%s' "$_now" | cut -c1-8). Recorded in the push line." >&2
      DRIFT_NOTE=" [DRIFT: gated $(printf '%s' "$_was" | cut -c1-8), pushed $(printf '%s' "$_now" | cut -c1-8)]"
    else
      echo "PUSH REFUSED: the tree changed since the last --gates run (stamp $(printf '%s' "$_was" | cut -c1-8), now $(printf '%s' "$_now" | cut -c1-8)) AND the patch-id differs too ($(printf '%s' "${_pid_was:-none}" | cut -c1-12) gated, $(printf '%s' "${_pid_now:-none}" | cut -c1-12) now), so the content itself changed. Run --gates again, or pass --allow-drift and it will be recorded in the push line." >&2
      exit 7
    fi
  else
    echo "gate stamp matches: the gates ran on this exact tree ($(printf '%s' "$_now" | cut -c1-8)); git tree $(git -C "$ROOT" rev-parse 'HEAD^{tree}' | cut -c1-12) at commit $(git -C "$ROOT" rev-parse --short HEAD)"
  fi
  # THE STAMPED TREE IS NOT THE PUSHED TREE WHEN SOMEBODY ELSE COMMITS IN BETWEEN. A stamp says "these gates ran on this tree", and the
  # tree is HEAD plus the working tree: another agent's commit moves HEAD without changing a file this run touched, and their commit then
  # carries OURS to origin inside their own push. Measured tonight: my --push refused on a stale stamp and the commit reached origin
  # anyway, carried by another agent's push. So the commit the gate stamped is recorded, and a push whose HEAD is not that commit is
  # refused by NAME. Discipline would have caught this once; a check catches it every time.
  if [ -s "$STAMP_REF" ]; then
    _gated="$(cat "$STAMP_REF")"; _headnow="$(git -C "$ROOT" rev-parse HEAD)"
    if [ "$_gated" != "$_headnow" ] && ! stamp_covers_head "$ROOT" "$_gated"; then
      echo "PUSH REFUSED: the gate stamped commit $(printf '%s' "$_gated" | cut -c1-8) and HEAD is $(printf '%s' "$_headnow" | cut -c1-8). The commit(s) between them were NOT gated by this run:" >&2
      git -C "$ROOT" log --oneline "$_gated..HEAD" | head -10 | sed 's/^/  /' >&2
      echo "  Re-run --gates on this tree, or push only the stamped commit. Another agent's push can carry yours to origin with no gate having run on it, which is why this is a refusal and not a warning." >&2
      exit 8
    fi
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
if "${G[@]}" -c "$TOK" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ERR"; then PUSHED="1"; echo "pushed to $BRANCH: $MSG${DRIFT_NOTE:-}${BYPASS_NOTE:-}"; post_push_checks; exit 0; fi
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
  # THE REBASE THAT ACTUALLY FIRES IS THIS ONE, NOT THE ONE IN THE RETRY LOOP. Measured at 02:26: the push said "after 2 attempts", the
  # commits were rebased here, HEAD moved off the stamped commit, and the push went out with the stamp still matching - the check I put
  # in the retry loop never ran, because the first rebase happens HERE. A guard in the path that does not execute is the same fault as a
  # check that never ran. So the stamped commit is verified immediately after this rebase too, before anything is pushed.
  if [ -s "$STAMP_REF" ] && [ "$(git -C "$ROOT" rev-parse HEAD)" != "$(cat "$STAMP_REF")" ] && ! stamp_covers_head "$ROOT" "$(cat "$STAMP_REF")"; then
    echo "PUSH REFUSED AFTER REBASE (exit 8): the gate stamped $(cut -c1-8 "$STAMP_REF") and the rebase onto origin/$BRANCH moved HEAD to $(git -C "$ROOT" rev-parse --short HEAD). NOTHING WAS PUSHED. The rebased tree has never been gated and a stamp that still matches after the tree moved measures nothing. Run: bash scripts/commit.sh --gates, then bash scripts/commit.sh --push." >&2
    exit 8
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
      # A REBASE REWRITES THE TREE THE GATE STAMPED, and the stamp check above ran BEFORE this loop. So a rebase inside the retry would
      # push a tree no gate ever saw while the record still said "gated" - measured tonight: the compiler agent gated 688afcf0, the push
      # rebased it, and origin carried a merge nobody gated. Re-running the gates inside the push path is not something this script can
      # do honestly (it would need the whole budget the gates already spent), so it REFUSES and asks for the two commands in order.
      if [ -s "$STAMP_REF" ] && [ "$(git -C "$ROOT" rev-parse HEAD)" != "$(cat "$STAMP_REF")" ] && ! stamp_covers_head "$ROOT" "$(cat "$STAMP_REF")"; then
        echo "PUSH REFUSED AFTER REBASE (exit 8): the gate stamped $(cut -c1-8 "$STAMP_REF") and the rebase moved HEAD to $(git -C "$ROOT" rev-parse --short HEAD). NOTHING WAS PUSHED. The rebased tree has never been gated, and a stamp that still matches after the tree moved measures nothing. Run: bash scripts/commit.sh --gates, then bash scripts/commit.sh --push." >&2
        exit 8
      fi
    fi
    if "${G[@]}" -c "$TOK" push -q origin "HEAD:refs/heads/$BRANCH" 2>"$ERR"; then
      PUSHED="1"; echo "pushed to $BRANCH after $try attempts: $MSG${DRIFT_NOTE:-}${BYPASS_NOTE:-}"; post_push_checks; exit 0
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
