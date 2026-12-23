# ADR-0039: H2C is final: core so3, wrapper ws3, pin map and pad modes

- **Date:** 2026-12-23
- **Status:** DECIDED by the owner in the Fault_V2_Diamond session (replies: 維持現狀並定案 for the layout, 核准 for the pin map).

## Decisions

1. **The layout stays as it is, as a finished study.** Core `so3` and Caravel wrapper `ws3` are the final versions, with their 18 OpenRAM memories. ChipFoundry's precheck does not
   accept OpenRAM any more, so this layout cannot be submitted. Fabrication would first need other memories, and then everything from the memory wrappers and synthesis on again.
2. **The pin map and the power-on pad modes are approved** as built into ws3: `asic/h2c/pinmap.csv`, `asic/h2c/pinmap.md`, `asic/h2c/wrapper/user_defines.v`.
   `asic/h2c/check_pinmap.py --self-test` compares the table with the wrapper RTL and the pad modes, pad by pad.
3. **The Wishbone map, the boot sequence and the clock plan are those of this RTL** (`asic/h2c/wishbone.md`, ADR-0036, `asic/h2c/cdc.md`). They are fixed because the layout contains them.

## What is frozen

| Item | Value |
|---|---|
| Core GDS before fill / netlist | `ccb32193cf0e3a8afd9c4570cdc01d22558cd92a194e6d37be0848a9ee80fe6d` / `e688ca4dfe37cdfa27e9f5eadd47c4ebbd8dd63145086e481ce99e3b9063bcd3` |
| Wrapper GDS before fill / netlist | `6231972817146b851570c2bcf6140969eccf4f6981f054e59de79acd358a14fa` / `3a6f133a9f990b8bfb1da988b4c3032a42eeccca2951113a457ae71a6d5e45df` |
| Results | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/`, `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/` |
| RTL | the committed files; each one has the hash of the RTL-to-netlist proof (`rtl_sha256` in the freeze record) |
| Archive | `E:/Codex/Fault_V2_Diamond/release/h2c-so3-ws3/`: database, GDS with and without fill, DEF, netlists, SPEF, reports; 29 files, each checked against its receipt |
| Freeze record | `evidence/runs/h2c_freeze_*` (EV-P5-H2C-FREEZE) |
| Tag | `h2c-so3-ws3-20261223`, local, not pushed |

## Rules after the freeze

- so3, ws3, the archive and the tag do not change. Any change gets new run names (so4, ws4) and new receipts, and the old ones stay.
- A layout-only change repeats the equality proof from RTL to the wrapper netlist, the full sign-off of core and wrapper, the nine corners and the precheck.
- An RTL change starts again at the H2C regressions and synthesis.
- A change of the pin map or a pad mode needs the owner's approval and a new wrapper sign-off.
- No limit is relaxed and no check is dropped to save a repetition.

## Known open points at the freeze

- The OEB check of the precheck and the electrical rule check were not run when this was decided. The owner approved running them. **Done later the same day** (`evidence/runs/p5_h2c_precheck_cvc_20261223T001512Z_99eea7/`): OEB PASS without a warning;
  electrical rule check without a finding once the outputs of the black-boxed SRAMs are declared as driven. Nothing in so3 or ws3 changed.
- No timing or simulation with the real Caravel harness, SRAM models for TT only. The full list is in `docs/datasheet/LIMITS.md`.
- No Magic rule check when this was decided. **Done later the same day** (`evidence/runs/p5_h2c_magic_drc_20261223T003305Z_aeb65d/`): 2 markers in the whole wrapper, so ChipFoundry's optional check does not pass. Both are metal 4 beside the
  abstract of an SRAM. With the SRAM as drawn there are none, so ws3 stays as it is. The tap distance rules for latch-up have 0 markers. A latch-up analysis beyond these rules was not done.
- Fabrication, payment, package and board are not part of this decision. Each needs its own approval.
