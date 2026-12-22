# R08: stretch goals, tracked (2026-12-17, all rows of the spec added 2026-12-23)

The pass condition asks that every stretch item is tracked and its gap stated. It does not ask that every item is met.

The first version followed the five items named in the R08 row. This version lists every "Diamond" target of spec section 11.
**6 of 13 are met, 2 partly, 5 not.** The full set of stretch targets is therefore not met. Nothing here changes a registered verdict,
and none of it is an official award criterion.

| # | Target | Status | Best evidence | Gap |
|---|---|---|---|---|
| 1 | Exact state: wider shapes and phases, sustained stress | **Met** | 14 fresh sets, 12,460 hops, 1,670,320 word checks, 0 mismatches (E33, SIM). 30 minutes on the board, 1,420,000 windows (12,000 distinct), 0 mismatches (E39, BOARD_MEASURED). | The stress run replays 12,000 windows. |
| 2 | Certified class: 100k windows on the board, complete adversarial tests | **Partly** | 274,750 distinct ECG windows on the board, 0 class and 0 logit mismatches (G10b-X, BOARD_MEASURED). 5,043 of 5,043 forged certificates rejected and 708,588 reduced cases per scheme (E28, E31, SIM). | The early-stop certificate unit was never built for the board. The board windows use the full computation. |
| 3 | At least 3 datasets, 4 as a stretch | **Met** | 4: Speech Commands (primary), Paderborn (CC BY-NC), CWRU (pilot), PTB-XL (ADR-0037). | Paderborn and CWRU have fewer than 30 units, so they count toward no verdict. |
| 4 | FPGA at 100 MHz, routed and on the board | **Not met** | 76.9 MHz routed and measured. 100 MHz misses by 1.588 ns (E37, ROUTED). | The critical paths are half-cycle paths in the 1.0-derived CPU and the region lock. Closing them needs RTL retiming. |
| 5 | Original 1.0 CNN: at least 50 % fewer cycles | **Met** | 11,304 to 852 cycles, 92.5 % fewer than the best 1.0 mode. All 1,004 windows give the 1.0 outputs (`benchmarks/cnn10/README.md`, SIM). | Simulation only. The engine is set up once after reset, which the count leaves out. With it 68.8 % fewer. |
| 6 | Streaming: 3× (aim 5×) against full recomputation, 1.5× against the strong software baseline | **Partly** | 34.5× against B6 (G10, primary cell, SIM). | 1.096× against B7. The gain comes from reusing the state, not from the hardware around it (R03). |
| 7 | At least 70 % fewer operations without moving the cost elsewhere | **Met** | 96.4 % fewer multiplications, and the whole hop is 34.5× shorter (G10, primary cell, SIM). | Primary cell. The other cells are 3.75× to 20.31×. |
| 8 | Data feed close to the hardware limit, with a gain on real work | **Met** | 89.9 % of the engine's peak on the primary cell, against 14 % in 1.0 (`ROOFLINE.md`, SIM). | It costs more logic, so the equal-resource claim fails (R04). |
| 9 | ASIC H2 closed again at 40–50 MHz, area at most 10 % above H1 | **Not met** | 40 MHz passes: setup +0.90 ns (E45, ROUTED, TT). | 50 MHz fails by 2.11 ns. The die is 20 % larger than H1 (9.537 against 7.946 mm²). |
| 10 | At least 60 % less energy per inference, with type and conditions | **Met as an estimate** | 90.6 % less than the 1.0 chip with the same 36 KiB, 74.5 % in the weakest of 10 cells (R06, ASIC_ESTIMATED, 25 MHz, TT). | No silicon and no measured board power. H2 draws 25 % more power while it runs. |
| 11 | At least 4 classes of external designs, compared fairly | **Not met** | 3: PicoRV32, CV32E40P, CV32E40P with XPULP. Cycles, own-clock time and equal-area synthesis (E49). | Two cores, one of them in two versions. None was placed and routed in sky130. |
| 12 | Several placement seeds, larger equal-resource study | **Not met** | 13 registered design points (E35), 4 floorplans each for H1 and H2 (E44), equal-area synthesis (E49). | No seed sweep. |
| 13 | Most stretch targets met and no core research row failed | **Not met** | R01 and R05 hold. | R02, R03 and R04 are NOT_SUPPORTED. |

## Changes against the version of 2026-12-17

- 100k windows on the board: now met. The earlier text counted about 40k, before the ECG run of 2026-12-21.
- External cores: the earlier text called this row met. The spec asks for four classes and there are three, so it is **not met**.
- Datasets: PTB-XL is the fourth.
- Row 5 was missing from every earlier list. It was measured on 2026-12-23.
