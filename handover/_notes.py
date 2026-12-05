"""Text that must travel with a stamped field, in one place rather than copied into each tool."""

# The grid phase is stamped because it is cheap and the axis is CLEAN - not because it is load-bearing. The 271/4/6/0
# non-manifold spread was an int32 edge-key overflow in the counter, fixed with int64 keys plus a pin, and mesh_extract
# is 0/0/0 at every phase. A field stamped for a reason that was withdrawn must carry the withdrawal, or the stamp
# resurrects the reason in the next reader's mind.
PHASE_NOTE = ('phase stamped as a record, not a caution: the phase axis was retracted as a fault 2026-12-04 '
              '(int32 edge-key overflow in the counter, fixed; mesh_extract 0/0/0 at every phase)')
