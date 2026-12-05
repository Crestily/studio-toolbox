#!/usr/bin/env bash
# Observes BOTH outcomes of the content-scoped stamp rule in a scratch repo: a change touching only scripts/deskchair_* must be
# ACCEPTED, one touching core/ (and separately pins, a test, a gate script) must be REFUSED. Exit 0 only if every case came out as required.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; . "$HERE/stamp_scope.sh"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; cd "$T"; git init -q; git config user.email t@t; git config user.name t
mkdir core scripts; echo 1 > core/a.py; echo 1 > scripts/pins.txt; echo 1 > scripts/gate.py; git add -A; git commit -qm base
BASE="$(git rev-parse HEAD)"; fail=0
case_() { # name expect(0 accept,1 refuse) path...
  local name="$1" exp="$2"; shift 2; git reset -q --hard "$BASE"
  for f in "$@"; do mkdir -p "$(dirname "$f")"; echo x >> "$f"; done; git add -A; git commit -qm c
  out="$(stamp_covers_head "$T" "$BASE" 2>&1)"; rc=$?
  if [ "$rc" = "$exp" ]; then echo "OK   $name -> rc=$rc (required $exp)"; else echo "FAIL $name -> rc=$rc (required $exp)"; fail=1; fi
  printf '%s\n' "$out" | sed 's/^/       /'
}
case_ "other lane harness + log + render only" 0 scripts/deskchair_x.py LOG_kernel.md renders/a.png
case_ "touches core/" 1 core/b.py scripts/deskchair_x.py
case_ "touches scripts/pins.txt" 1 scripts/pins.txt
case_ "touches a test file" 1 scripts/test_foo.py
case_ "touches a gate script" 1 scripts/gate.py
case_ "no change at all" 0
exit $fail
