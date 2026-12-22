# Wrapper floorplan and staging (first draft, 2026-12-18)

Superseded by the built layout: core floorplan `h2c_c4j`, frame and wrapper by `wrapper/build.sh`. Kept for the reasoning.

H2 at 2644 × 3607 µm exceeds the available height by 87 µm. Rebuild
from RTL with the ChipFoundry fixed DEF boundary and pins at 2920 × 3520
µm (width/height 0.830). The H2 flow references a standalone pin_order.cfg
absent from this checkout. Do not apply standalone pin ordering here.

Use ../h2/flow/make_configs_h2.py's bank order and 683.10 × 416.54 µm
footprint. Place three N-oriented macros per row, bottom up, left to
right, IMEM 0–7, DMEM 0–7 then scratch 0–1. Lower-left origins in µm

* X = 168, 1118, 2068
* Y = 124, 694, 1264, 1834, 2404, 2974

This leaves 266.90 µm horizontal and 153.46 µm vertical channels.
Reserve 20 µm halos initially, place logic in the channels and check
SRAM input access, clock fanout, congestion and boundary clearances.
Revisit H2 driver anchoring only after checking new instance names.

## Staging in a separate active shuttle checkout

1. Replace verilog/rtl/user_project_wrapper.v and openlane/user_project_wrapper/config.json
   with these drafts. Retain fixed_dont_change, signoff.sdc and defines.v.
   Resolve every GPIO_MODE_INVALID in user_defines.v for pads 5–37.
   Start with management inputs, pull up RX 8 and keep its board source
   idle high. Preserve fixed 0–4. Transfer pad ownership via firmware.
2. Stage v2/rtl as rtl/ beside config.json and the H2 SRAM blackbox,
   antenna LEF, trimmed GDS and TT Liberty under macros/ there. Confirm
   all views are consistent. Use the H2 source list, including soc/fv2_soc.sv
   as fault_v_soc. Avoid duplicate legacy modules and check Caravel names.
3. Validate config keys against the installed LibreLane version. This
   replaces the template's example macro-only strategy with full synthesis,
   placement, rails, taps, CTS and routing. Check these defaults are enabled.
   Use a 40 ns clock (25 MHz), the period H2 was signed off at (TT/FF); the slow corner needs 45 ns without
   fill margin and 48 ns with it (../h2/signoff/fillmargin/RESULTS.md). The template's 25 ns is not met by H2.
   TT is for exploration. Resolve SRAM corner coverage before sign-off.
4. Preserve all eight supply ports and fixed rings. Connect standard cells
   and all 18 SRAMs to vccd1/vssd1 only. Start with template 3.1 µm straps
   at 180 µm pitch in both directions. Check the macro connection regex
   against flattened names and confirm LEF power pin names (assumed
   vccd1/vssd1). Verify actual strap intersections and vias on every bank,
   rail continuity, domain separation, IR/EM and ring alignment. Never
   short unused harness domains into the core.

Before release rerun harness STA, powered RTL/GL, DRC, LVS with SRAM SPICE,
antenna, density, grid, XOR and the active ChipFoundry mpw_precheck.
