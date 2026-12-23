# Magic rule check of wrapper ws3

The sign-off of ws3 used KLayout for the design rules. This is a second, independent tool with its own rule file: Magic 8.3.623, style `drc(full)`, on the same GDS
`6231972817146b851570c2bcf6140969eccf4f6981f054e59de79acd358a14fa`. It is `magic_drc`, an optional check of ChipFoundry's precheck, code unchanged. Nothing in ws3 changed.

**Result: FAIL, 2 markers in the whole wrapper**, both of rule met4.5b (metal 4 beside metal 4 wider than 3 um: 0.40 um). Everything else has 0 markers, also the latch-up
rules LU.2 and LU.3 (distance from a transistor diffusion to the next substrate or well contact below 15 um). It took 16 minutes. The file `magic_drc_check.total` says 1.25, because the precheck turns a count n into (n + 3) / 4.

## The two markers come from the SRAM's abstract, not from real metal

ChipFoundry's script replaces the SRAM by the PDK's abstract view. Its metal 4 blockage covers the whole macro up to 0.62 um from the edge and counts as one wide metal.

| Place (um) | Our metal 4 | To the wide blockage | To the real metal 4 of the SRAM |
|---|---|---|---|
| 1797.99, 2253.03, above the SRAM at 1118.28, 1836.80 | wire | 0.438 um in a straight line, 0.310 um in x and in y | 1.050 um, a strap 1.74 um wide |
| 1797.98, 2407.02, below the SRAM at 1118.28, 2406.80 | via pad | 0.493 um in a straight line, 0.295 um in x and 0.395 um in y | 1.135 um, a strap 1.74 um wide |

- Both places are a corner beside a corner. Magic measures this rule in a square window, so 0.31 um in x and in y is a marker although the straight distance is above 0.40 um.
- No real metal wider than 3 um is near, so the 0.30 um rule applies there, and it is met three times over (`distance/`).
- The same Magic rules on the same places with the SRAM as drawn in the GDS: **0 markers** (`controls/magic_real_sram.tsv`).
- KLayout's version of the rule (m4.5ab, straight distance) ran on the complete GDS with the real SRAM metal in the sign-off: 0 markers.

The status stays FAIL, because the official check with its own settings does not pass. No rule was relaxed and no waiver was used. The layout is final (ADR-0039) and was not changed for this.

## Controls

| Control | Result |
|---|---|
| Three areas of 100 x 100 um unchanged | 0 markers |
| Two metal 5 squares drawn 0.5 um apart | found, 2 markers of met5.2 |
| Tap cells without their tap diffusion in the same areas | found, 4,901 markers of LU.2 and 4,791 of LU.3 |
| A metal 4 plate 3.02 um wide, 0.35 um beside the strap of the real SRAM | found, 5 markers of met4.5b |

## Limits

- The inside of the 18 SRAM macros is not checked, as in ChipFoundry's script. With the real SRAM layout Magic reports markers inside the macro (seen at its edge in the last control: nwell.5a).
- The tap distance rules are a necessary condition against latch-up. Injected current, pads and the harness are not analysed.
- The GDS is the one before dummy fill, as in the rest of the precheck. The filled layout has its own KLayout check in the ws3 receipt.
- The controls ran on small areas (`precheck/magic_controls.sh`) with the same rule style, not as a second full run.
