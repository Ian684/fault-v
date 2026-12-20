# R06, ASIC same-capacity layer (2026-12-17)

R06 asks for ablation, independent audit and strong controls behind the core claims, **and** an ASIC same-capacity Pareto
benefit. This file covers the ASIC part only. Evidence class: ROUTED (area, power) + SIM (cycles).

## Setup
- **H1**: 1.0 SoC, W24/W26 final `h1c_pg_r1`. **H2**: 2.0 SoC, G9 so2 (ADR-0033).
- Both have 18 × sky130_sram_2kbyte (36 KiB, E41), sky130 TT, the same LibreLane image, and sign-off at 25 MHz.
- Cycles: G10 frozen pairs table (B10 vs the 1.0 SoC baselines). The 1.0 SoC can run only the pu3 and f9 cells (10 cells);
  the speech models exceed its capacity.
- Power: each chip's own gate-level activity. H2: C08 active hop, 42.18 mW. H1: its "mixed" VCD workload, 33.83 mW.
- Script: `asic/r06/r06_same_capacity.py`. Output: `evidence/r06/same_capacity.json` (sha256 `2fc9bcebf45317bd5fd710101b96ced403f862b2c436362d1570d3204fd97420`).

## Result (H2 over H1, 10 cells: geomean, min-max)
| vs the best 1.0 baseline H1 runs (B2, DMA + DOT4) | value |
|---|---|
| die area | **1.20×** (9.537 vs 7.946 mm²); std cells about 2.0× (0.888 vs 0.437 mm²) |
| power while computing | 1.25× (42.2 vs 33.8 mW) |
| speed (cycles = time, same 25 MHz) | **13.2×**, 4.9-33.8× |
| energy per inference | **10.6×**, 3.9-27.1× |
| work per die area | **11.0×**, 4.1-28.2× |

Against B1 (custom ISA firmware) the ratios are 16.8× speed and 13.5× energy; against B0 (plain RV32I) they are 546× and 438×.
H2 costs 20% more die area and 25% more power. It is faster, uses less energy per inference and does more work per area in
**every** one of the 10 cells. After the R06 audit (2026-12-20) the claim is restricted, by owner decision, to these efficiency objectives (speed SIM; energy per inference and work per die area ASIC_ESTIMATED) at 1.20x die area and 1.25x active power. It is not a dominance claim on raw area or power.

## Limits
- H1's power comes from its own workload, not the G10 cells. The SRAM (25.2 mW on both, per clock) dominates both chips,
  so the power ratio moves little with the workload.
- B0-B2 cycles are SIM with data preloaded to DMEM; B10 streams its input (ADR-0024).
- Cells are pu3/f9 only, and both have fewer than 30 units: they are `limited` in G10 and no G10 verdict uses them.
- These are sign-off tool results, not silicon.
- The rest of R06 (ablation summary, independent audit G11, strong controls) is not covered here.
