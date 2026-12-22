# Sign-off ws2 of the Caravel wrapper: FAIL (kept)

The wrapper's supply rings, which are its vccd1 and vssd1 pins, were connected to nothing. The chip would have had no power.

- **Cause.** `wrapper/assemble.py` looked for the core's met5 straps in the spelling `( x * )`; OpenROAD writes `( x y )`. It found none, drew no strap out to the rings and did not
  say so. Every wrapper run from w0 to w16 has the fault. The core (so3) is not affected: its supplies are one connected net each.
- **How it was found.** The IR step refused (`ir_error.txt`: PSM-0069, 2,004 unconnected shapes). The LVS step saw it too: netgen's last word is "Top level cell failed pin matching"
  and its error count is not 0 (`lvs_final_result.txt`, `metrics.json`), so the chain's verdict was FAIL on both.
- **Repair.** `straps.tcl` (w16 to w17, same netlist): 23 straps per supply to both sides, 0 new DRC markers, 0 antenna violations. `assemble.py` now accepts both spellings and stops
  if it finds fewer than 10 straps; `pin_vias.tcl` runs OpenROAD's supply connectivity check on every wrapper build; the verdict now also needs netgen's final result
  "Circuits match uniquely." and a different one for the shifted-pin control. That stricter verdict passes on H2 so2 and on the core's so3 (53 of 53 checks each).
- `supply_w16.txt`, `supply_w17.txt`: an own union-find over all supply shapes, before and after: 2 separate parts, then 1.
- Timing, equivalence and precheck of ws2 are kept here for the record; the supplies do not change them, but the wrapper's results are those of its next sign-off.
- The precheck's lvs group did not run here (the container has no /bin/bash); its FAIL in `precheck.json` says nothing about the layout. The 264 markers of klayout_beol are all
  inside the OpenRAM macro.
