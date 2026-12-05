"""Say, from the branch alone, which commits were never gated. Exit 1 while any commit after the last gated one exists.

THIS IS A REPORTING TOOL, NOT A GATE UNIT. Do not add it to the pin set and do not call it from scripts/commit.sh: it is
red by construction until the gate runs and the frontier advances, so a gate that depended on it could never pass and the
frontier could never advance to clear it. A check whose failure condition is the thing it is waiting for is the fault
this file exists to record, not one to reproduce. If it must be enforced, enforce it at push time by whoever pushes.

The gate stamp lives in .git/studio_gate_stamp: local to one clone, one value, naming a tree and not a commit. So a
commit that was never gated cannot be recognised from git log, and the only honest record is a rule that history can be
checked against. The rule is in ungated_commits.json: a commit is gated if and only if it is an ancestor of
last_gated_commit. This script applies it and prints the set. Nobody has to read a log paragraph to know.
"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
doc = json.load(open(os.path.join(ROOT, 'ungated_commits.json')))
last = doc['last_gated_commit']
# Commits whose changes are confined to the register itself are the instrument's bookkeeping, not body changes - the same
# exclusion commit.sh makes for scripts/pin_costs.json and scripts/pin_state.json. Without it the register could never
# report an empty set: its own update would always be the one commit it flags.
# SCOPED TO THIS TASK'S PATHS. Nineteen agents push to this branch; an unscoped frontier makes every other agent's new
# commit look ungated in this clone the moment anyone fetches, which is false - they were gated in their own clones. The
# scope is in the register, beside the rule, so it can be read and changed in one place.
out = subprocess.run(['git', '-C', ROOT, 'rev-list', '--reverse', '%s..HEAD' % last, '--'] + doc['scope_paths'],
                     capture_output=True, text=True).stdout.split()
print('last gated commit: %s (%s)' % (doc['last_gated_short'], last))
print('ungated commits after it: %d' % len(out))
for c in out:
    subj = subprocess.run(['git', '-C', ROOT, 'log', '-1', '--format=%s', c], capture_output=True, text=True).stdout.strip()
    print('  %s  %s' % (c[:8], subj[:96]))
sys.exit(1 if out else 0)
