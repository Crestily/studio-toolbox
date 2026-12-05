"""THE PIN GATE'S COUNTER: the number a pin file reports about itself, AT RUN TIME.

scripts/pins.py used to read a pin file's exit status and its last printed line. A file that printed ALL OK while an assertion
inside it had never run was indistinguishable from one where every assertion ran, and core/test_sheet1.py did exactly that for a
night: two pytest-style functions were defined BELOW the file's exit, so the gate certified behaviour nobody had executed.

This counter is incremented BY THE CHECK AS IT RUNS. core/pinrun.py rewrites each `assert` statement and each `chk(...)` call in a
pin file to bump it first, so a number can only exist if the check executed. Nothing here counts by reading the source: the source
count is scripts/pins.py's separate audit, and the two are compared.

N counts EXECUTIONS (a check inside a loop counts once per iteration); SITES is the set of statement positions that ran. The gate
compares SITES against the source's sites, because that is the question "did every pin execute" - and reports N separately,
because that is the question "how much did it check".
"""
import os

N = 0               # checks executed, one per iteration
SITES = set()       # the statement positions that executed
ARMED = False       # True only under core/pinrun.py: a direct run cannot count itself and says so rather than printing 0
REPORTED = False


def bump(site):
    global N
    N += 1
    SITES.add(int(site))


def report():
    """Print the gate's line. Every pin file calls this last, and pinrun.py calls it if a file has no call of its own."""
    global REPORTED
    REPORTED = True
    if ARMED:
        print('ASSERTIONS EXECUTED: %d' % N)
    else:
        print('ASSERTIONS EXECUTED: n/a - this file counts only under scripts/pins.py, which instruments it')
