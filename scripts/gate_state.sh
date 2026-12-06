# Done-record helpers for scripts/commit.sh, sourced. Kept in their own file so core/test_gate_state.py can run the SAME functions.
# A unit's record is: name files assertions fingerprint [served]. The fingerprint is the hash of the unit's file list under the plan that
# is current NOW. A record counts as done only when (a) its fingerprint equals the unit's current one and (b) it looked at
# something: a pin unit with files in scope must have executed at least one assertion, or had at least one SERVED FROM CACHE
# (field 5). A CACHE-SERVED UNIT CAN NEVER SATISFY THE OLD RULE: all its pins are byte-identical to their green runs, so it
# executes 0 assertions and its record was never valid - the gate ran the same unit again and again, printed GATES INCOMPLETE
# naming it, and never said the cache was why. Counting the served assertions is the honest fix: they are the pins' own green
# runs, they are what the unit looked at, and the line that records them says which they were. The old record was keyed by NAME only, so a
# rebalanced or re-cut plan reused "pinN already ran" for a different file set and the gate reached GATES COMPLETE over files that
# never ran.
# gs_fp UNIT PLANTEXT : fingerprint of UNIT's files in the plan text printed by `pins.py --plan`. mesh has a fixed one.
gs_fp() {
  if [ "$1" = "mesh" ]; then echo mesh; return; fi
  printf '%s\n' "$2" | awk -v k="${1#pin}" '$1=="group" {split($2,a,"/"); if (a[1]==k) {sub(/^group +[0-9]+\/[0-9]+ +[0-9]+ s +/,""); print}}' \
    | tr ',' '\n' | sed 's/^ *//;s/ *$//' | sed '/^$/d' | sort | tr '\n' ' ' | { sha1sum 2>/dev/null || shasum; } | cut -c1-12
}
# gs_done UNIT STATEFILE FP : 0 only for a valid record
gs_done() { awk -v u="$1" -v fp="$3" 'NR>1 && $1==u && $4==fp && (u=="mesh" || $2==0 || $3>0 || ($5+0)>0) {f=1} END{exit(f?0:1)}' "$2"; }
