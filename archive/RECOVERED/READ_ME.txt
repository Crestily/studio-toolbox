Recovered from the studio agent's own transcript (chat_events), not retyped.

1. Every file under /downloads/... is a byte-exact copy of a full file write the agent
   made earlier today (cat > file <<'EOF' or a write tool call). The newest full write
   is the file; older full writes sit beside it as .v1, .v2.

2. IMPORTANT CAVEAT: after those full writes the agent applied many in-place patches
   (python str.replace / sed). Those patches are NOT replayed here, so a recovered file
   is the state right after its last full write, not necessarily its final state.

3. section_loft_core5_as_of_2122.txt is the exception and the most valuable file:
   it is a verbatim listing of core5.py lines 5-48 printed at 9:22 PM, minutes before
   the wipe. That is the FINAL original section_loft (with lean/roof_r already applied)
   plus fender_flare, groove, dish and rake, exactly as they were.

Use these as ground truth. Do not re-derive a tool whose original source is here.
