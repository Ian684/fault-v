# ADR-0033: G9 verdict — H2 ASIC sign-off (so2), documented shortfalls

- **Date:** 2026-12-17
- **Status:** ACCEPTED (agent verdict under the owner's delegation; the owner may overturn it).
- **Evidence:** EV-G9-SO2, EV-G9-FP, EV-G9-E45-SAIF, `G09_REPORT.md`, ADR-0031 (flow). Number 0032 is reserved for the H2T-1
  core ADR, which was drafted in parallel.
- **Evidence class:** ROUTED (sign-off tool flow on sky130A), with SIM activity for power. Not silicon, not ASIC_ESTIMATED.

## 1. What was signed off

H2 = the 2.0 SoC RTL as frozen for G8 (ASIC top, 18 × sky130_sram_2kbyte_1rw1r_32x512_8), implementation p860x590k5r,
sign-off run so2 (2026-12-14): GDS 78b6d0f9…, netlist da1173e0…, LibreLane image 02d50f25…, PDK Ciel 8afc8346.

## 2. Rows

| Row | Verdict | Basis |
|---|---|---|
| E41 | PASS | tools, PDK, SRAM, SDC identity with H1; memory capacity equal (owner's reading of "same capacity", 2026-12-17) |
| E42 | PASS | 25 MHz TT, 3 RC corners: setup +8.40 ns worst, hold +0.137 ns, 0 slew/cap/fanout; DRC 0, LVS 0 (negative control fails, 43), antenna 0 |
| E43 | PASS | density 0 failed windows on every layer, BEOL fill DRC 0, static IR 0.585 mV, average EM ≤ 20% of limit; IR/EM rerun with workload activity 0.612 mV / 20.2% |
| E44 | PASS | same floorplan method on H1 and H2 (4 trials each, smallest zero-overflow GRT) |
| E45 | PASS | logic/SRAM split, activity sensitivity, 40 MHz met / 50 MHz not, workload power from gate-level SAIF: 42.2 mW per active hop, 40.6 mW waiting |

The LVS interface view was checked independently afterwards (review t6 #7/#8, `evidence/g9/so2/verify_core_lvs_view.json`): no defect.

## 3. Verdict

**G9: PASS WITH DOCUMENTED SHORTFALLS.**

Shortfalls (each is carried to PRESILICON / H2T, none is hidden by this verdict):
1. Sign-off corner is TT only. Multi-corner analysis (P3): SS 100 °C 1.60 V fails setup at 25 MHz (−2.00 ns; passes at
   45 ns) with thousands of slew/cap violations; FF −40 °C 1.95 V hold margin +0.0018 ns. Repair is planned on H2T.
2. 50 MHz is not met (−2.11 ns worst RC); the design is signed off at 25 MHz and closes at 40 MHz in TT only.
3. The SRAM has only a TT liberty, and its OpenRAM power model is per clock (no read/write/deselect difference); the full
   macro SPICE characterisation does not run on this machine (PRESILICON P2).
4. OpenROAD's built-in STA flags 8 pins ≤ 0.0009 pF over max cap at RC max that the sign-off OpenSTA 3.1 passes; to be fixed in
   the next physical iteration.
5. No tape-out, package or silicon measurement: every number is a tool result, not a measured one.

## 4. Consequences

G9 is closed for H2. Further physical work (multi-corner repair, DFT, Caravel harness, precheck) happens on H2T under the
PRESILICON plan; H2 stays the signed-off reference.
