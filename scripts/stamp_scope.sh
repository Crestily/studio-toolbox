# stamp_scope.sh: the content-scoped stamp rule that commit.sh applies after a rebase. SOURCED, defines two functions.
# THE RULE (written in the project log, now implemented): a push by another lane invalidates a gate stamp ONLY IF it touches
# gated content: core/, scripts/pins.*, a test file, or a gate script. Anything else (other lanes' harness scripts, logs, renders)
# leaves the stamp valid. The check compares the TREE the gate stamped with the tree now at HEAD, so my own commits (identical
# content after a rebase, new hashes) never count as a change; only what other lanes brought in does.
GATED_RE='^(core/|scripts/pins|scripts/(gate|commit|stamp_scope|pin_cache|check_pins_coverage|check_tree|silhouette_gate)\.|scripts/[^/]*test_[^/]*$|tests/|gate_hashes\.json$)'
# stamp_covers_head REPO GATED_COMMIT : 0 = the stamp still covers HEAD (prints the paths that decided it), 1 = refuse (prints the gated paths)
stamp_covers_head() {
  local repo="$1" gated="$2" head changed gp
  head="$(git -C "$repo" rev-parse HEAD)"
  [ "$gated" = "$head" ] && return 0
  git -C "$repo" cat-file -e "$gated^{commit}" 2>/dev/null || { echo "stamp scope: gated commit $gated is not in this clone, refusing" >&2; return 1; }
  changed="$(git -C "$repo" diff --name-only "$gated" "$head")"
  gp="$(printf '%s\n' "$changed" | grep -E "$GATED_RE" || true)"
  if [ -n "$gp" ]; then
    echo "stamp scope: REFUSED, gated paths changed since the stamped commit:" >&2; printf '  %s\n' $gp >&2; return 1
  fi
  echo "stamp scope: ACCEPTED, $(printf '%s\n' "$changed" | grep -c .) path(s) changed since the stamped commit, none gated. Paths that decided it:" >&2
  printf '%s\n' "$changed" | sed 's/^/  /' | head -40 >&2
  return 0
}
