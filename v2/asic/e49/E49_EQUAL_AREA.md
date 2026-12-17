# E49 equal-area layer (2026-12-17)

Question: per unit of logic area in the same node, does H2 (B10 firmware on the 2.0 SoC) still do more work per cycle
than the external cores? Evidence class: **SYNTH** (std-cell area after synthesis) combined with **SIM** cycle ratios from G10.

## Method
- One synthesis flow for all: LibreLane (image sha256:02d50f25…), Yosys with slang, SYNTH_STRATEGY "AREA 0", flatten,
  40 ns, sky130A sky130_fd_sc_hd (Ciel 8afc8346). Script: `asic/e49/run_e49_synth.sh`; H2 is its sign-off synthesis `s1`
  (same settings, `design_h2/config.json`).
- Baselines as registered in G10 (ADR-0027): B4 PicoRV32 with ENABLE_FAST_MUL/DIV, BARREL_SHIFTER, dual-port regs;
  B5P CV32E40P COREV_PULP=0 FPU=0; B5 CV32E40P COREV_PULP=1 FPU=0; clock gate = the core's simulation latch gate.
- Area: std-cell area only. No SRAM in any of them (the 18 H2 macros are black boxes, area 0 here).
  H2 counts the whole SoC logic (CPU, 2.0 sequencer and engine, 1.0 accelerator, DMA, UART, loader, MMIO); the baselines
  count the core only. This favours the baselines.
- Ratio: `per_area = cycle_ratio(B10 vs baseline, G10 pairs_table median) x area(baseline) / area(H2)`. Same clock
  assumed (cycle based). `asic/e49/e49_equal_area.py` -> `evidence/e49/equal_area.json` (sha256 `e8b621dd7cdccdd8d5d535464b3623f129e561a3973d54366a35f5fe84ccf8a5`).

## Result
| | std-cell area (um2) | cells | cycle ratio, geomean of 10 cells | per-area ratio, geomean | min | max | cells < 1 |
|---|---:|---:|---:|---:|---:|---:|---|
| H2 (whole SoC logic) | 686,578 | 67,414 | | | | | |
| B4 PicoRV32 | 174,126 | 14,692 | 40.9x | **10.4x** | 2.17x | 29.7x | none |
| B5P CV32E40P | 215,881 | 18,654 | 9.2x | **2.89x** | 0.61x | 8.32x | pu3_gap/32, pu3_gap/64 |
| B5 CV32E40P + XPULP | 346,590 | 32,453 | 3.5x | **1.77x** | 0.52x | 4.79x | pu3_gap/32, 64, 128; f9_gap/128 |

Reading: per unit of logic area H2 is ahead on the geometric mean against all three, but **not in every cell**: on the
GAP models at small hops, CV32E40P (with and without XPULP) does more work per cycle per um2. This is reported as a
negative result, not averaged away.

## Limitations
- Synthesis area, not placed-and-routed area; the external cores were not taken through P&R or STA in sky130.
- Cycle ratios are G10 SIM medians of B10 on the G8 K4 RTL (CPU_REQ_REG=1, CPU_REQ_DEC=1); the H2 ASIC top uses the
  defaults (0, 0). Same SoC RTL and SEQ_P=1 otherwise; the cycle effect of the two options was not re-measured.
- Same-clock comparison only; ASIC clocks of the baselines were not measured. Memory is excluded on every side.
