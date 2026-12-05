# LOG_complete1: Completeness Gate (own log; docs/LOG.md untouched)
Files added: core/complete1.py, core/test_complete1.py, scenes/complete1_lamp.py, scenes/complete1_image.py, LOG_complete1.md. No shared file edited.
Base commit: bbb09d9.
Test: python3 core/pinrun.py core/test_complete1.py -> ALL OK, ASSERTIONS EXECUTED: 332.
Gate: rebased onto origin/main 9e35aa8 (my 11 commits on top), then `bash scripts/commit.sh "..." complete1-gate --gates` ran to the end on tree 8376e034:
mesh unit green (35-37 s), pin units pin1 pin2 pin3 green, "GATES COMPLETE (SCOPE EMPTY)": every pin was out of scope for this diff, so the pin units
executed 0 files and 0 assertions. That is a fact about the diff (five new files, no existing file touched), NOT a pass of the pin set.
With STUDIO_PINS_SCOPE=all the plan refused pin1 (a single pin, ~70 s est, 147 s worst case against a 100 s bound): a refusal, not a red; it was not run.
STUDIO_ALLOW_OVERSIZE=1 did not change that on this box. The pin set was therefore NOT run in full on this commit.
DEPENDENCY (specific, not pending): core/test_complete1.py is not in the default gate scope until a person adds this one line to scripts/pins.txt
(file has one owner; I did not edit it). Paste verbatim, as a new last line:
core/test_complete1.py       # 0.08 s: the Completeness Gate refuses an incomplete description and passes a complete one, on the lamp and on a door; every rule has a counterexample
Until then the default gate reports SCOPE EMPTY for this branch. Separately, STUDIO_PINS_SCOPE=all refuses pin1 (not mine); see the gate note above.
Not measured: the sensitivity table is PREDICTED (core/complete1.py PREDICTED). The lamp spec is one author's parse, not an independent read.

NEXT, recorded and not built: an ordered question queue. An ambiguous failure names an upstream guess. For each upstream guess, count the
ambiguous failures it blocks; the guess blocking the most is the next question to ask, with the failures as the reason. Same arithmetic as the
roadmap's marginal counts. The gate would then say which judgement it needs first and why, from the build's own failures.
Charge rule (built): a failure is charged to a cell only if the failed measurement is the one the cell's rule owns (MEASURE_OF).

GATE FINDINGS (measured, 2:02 AM): (1) Appending one line to scripts/pins.txt put 31 of 31 pins in scope ("the gate itself changed"), so declaring your own pin costs the whole set, including pin1, which the gate refuses before it runs (~70 s est, 147 s worst case vs 100 s bound). Routed; the fix proposed is to diff pins.txt by line. This branch is held with the line in the same commit as the test so that fix scopes only core/test_complete1.py.
(2) The gate printed that pin1's file is green with 11 of 42 check sites never run (lines 120, 122, 129, 130, 144, 146, 148, 151, 164, 165, 166): a pass reported over skipped assertions. Not mine; same fault class as a green that executed less than it claims.

GATE RUN 2:06-2:07 AM, tree 050de38a, `bash scripts/commit.sh "complete1 gate" complete1-gate --gates`, twice (resume): invocation 1 ran mesh (rc=0, 35 s) and stopped on the 85 s budget with "GATES INCOMPLETE: unit(s) pin1 pin2 pin3 have not run on this tree - they did not run at all, which is not the same as red". Invocation 2: "SCOPE 31 of 31 pins in scope, 0 skipped - the gate itself changed (scripts/pins.txt)", then "REFUSED BY THE BOUND GUARD (STUDIO_PIN_BOUND=100 s): unit 1 of 3 is estimated at ~70 s ... worst case is 147 s against a 100 s bound". PUSH BLOCKED, exit 8. Not run: STUDIO_PIN_UNITS, STUDIO_ALLOW_OVERSIZE, --push. Blocked by the gate, not by anything in this branch.

GATE RUN 2:10 AM on origin/main 3c9fb10 (scope fix in): "SCOPE 1 of 31 pins in scope, 30 skipped - changed against origin/main: LOG_complete1.md, core/complete1.py, core/test_complete1.py, scenes/complete1_image.py, scenes/complete1_lamp.py, scripts/pins.txt". My pin: green 0.08 s, 332 assertions, but "5 of 124 check site(s) NEVER RAN (line 25, 36, 41, 84, 146)" -> PIN GATE refused, PUSH BLOCKED (exit 6). The gate was right. The sites were `assert False` after a call that must refuse. Line 84 was a real hole: it expected an AssertionError from override(), and `assert False` raises one too, so it passed even if override() accepted a bad reason. Fixed by raising a NoRefusal exception instead; shown to bite by removing the reason check in override() (test then fails at line 88), then restored.
