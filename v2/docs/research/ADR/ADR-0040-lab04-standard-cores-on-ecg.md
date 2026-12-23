# ADR-0040: Standard RISC-V cores on the ECG cells: run by the ecosystem, audited here

- **Date:** 2026-12-23
- **Status:** ACCEPTED. The owner approved the ecosystem's registration (receipt in its commit d6b438d) and ordered this side's part the same day.
- **Concerns:** ADR-0037 section 4. That file is locked by its hash, so the deviations are written down here.

**What was missing.** ADR-0037 says that the external baselines B0 to B5 run on the ECG cells if the model fits them. The frozen registry of G10b lists only B6, B7 and B10. Nobody ran B0 to B5, and nobody wrote down why
(`docs/reviews/G10B_AUDIT.md`). No rule of G10b uses them, so its verdicts do not change.

**What is done instead.** The ecosystem project needs three of these cores for its row LAB04 and had a harness for them.
1. The ecosystem runs B3, B4 and B5 under a registration of its own (its ADR 0052, `contracts/lab04_registration.json`, sha256 `e88da2bb935be69b7c01ccaf6a2fa3c3a92d84557aa88f7da3acc8b63c309209`).
2. This side audits the archived traces with its own oracle, its own B10 records and its own statistics: `benchmarks/lab04_audit/audit.py`. `test_audit.py` changes a correct set of traces in 86 ways, and the audit notices each one.
3. The ecosystem also runs B0, B1 and B2 on the same cells and patients, and later all six cores on the PYNQ-Z2 (its ADR 0057, `contracts/lab04_extension.json`, sha256 `0f91e9ff5c39f7fc01779850790c708fdf0a594feb8075ca8c73dca769035041`, committed before the first of these runs).
   This is outside the registration of LAB04. This side audits the simulations with `benchmarks/lab04_audit/extension.py`; `test_extension.py` makes 24 changes, and each one is noticed. The board part came later the same day, see the last section.

| | Core |
|---|---|
| B0, B1, B2 | the 1.0 chip: plain RV32I, with its custom instructions, with its DOT4 engine |
| B3 | the 1.0 core with the standard multiplier (Zmmul) |
| B4 | PicoRV32, RV32IM |
| B5 | CV32E40P, RV32IM with its Xpulp SIMD instructions |

**Deviations from ADR-0037.**
- **Another harness.** Not the one of G10b, but the ecosystem's, with the frozen G10 firmware (`e2cd0de`) and simulators of the core alone. The input is preloaded, and B4 and B5 have an ideal memory that answers after one cycle, which favours them.
- **Four of eight cells.** Both models at hop 32 and hop 64. At hop 128 and 256 fewer than 40 warm hops fit into the 16 KiB of data memory. A pilot has them on the tune fold only.
- **Fewer hops per patient.** 71, 45, 156 and 78, as many as fit. B10 uses the same hop numbers from its frozen records.
- **Not blind.** Direction and rough size were known from the pilot before the registration. New are the 30 patients of the test fold, exactness there, and intervals.
- **One restart.** The first start of the registered run was stopped after 35 simulations, because the computer ran out of memory, not because of a result (folder `lab04-registered-20261223T050501Z-ddb75061` there, kept). The finished simulations
  were reused, as the registration allows.
- **Cycles only.** No time and no energy: these cores have synthesis estimates but no placed design, and B5 misses 50 MHz in that estimate.

**Result of LAB04 (SIM, `evidence/runs/lab04_audit_20261223T082531Z_f8c20b/audit.json`).** The ecosystem's run `lab04-registered-20261223T052023Z-6eee3e7a` (commit 7aa3ad8) is complete: 360 simulations, 31,500 hops, every output right.
This audit finds the same median for each patient, and the same ratios, intervals and verdicts in all 12 comparisons.

| Cycles of the core / cycles of B10 | flat, hop 32 | flat, hop 64 | gap, hop 32 | gap, hop 64 |
|---|---|---|---|---|
| B3 | 122.32× [122.31, 122.32] | 135.39× [135.38, 135.40] | 11.20× [11.20, 11.20] | 16.93× [16.93, 16.93] |
| B4 | 87.61× [87.61, 87.61] | 93.96× [93.96, 93.96] | 7.459× [7.458, 7.459] | 11.17× [11.17, 11.17] |
| B5 | 6.364× [6.363, 6.364] | 7.123× [7.122, 7.123] | 1.001× [1.001, 1.001] (no claim) | 1.297× [1.296, 1.297] |

Median of 30 patients with the 95 % interval of ADR-0024. The primary comparison is B5 on flat hop 32. B10 needs fewer cycles in 11 of 12 comparisons. Not faster: B5 on gap hop 32 (1.001×).
A claim needs a ratio of at least 1.05 and an interval above 1. There B5 and B10 need the same number of cycles to within 0.2 %.

**Result for B0, B1 and B2 (SIM, outside LAB04, `extension_simulation.json`).** The run `lab04-own-run-20261223T054522Z-846c5892` (commit 72af93b) is complete: 360 simulations, 31,500 hops, every output right.
It repeats the 360 runs of B3 to B5 in the simulator of the board design, with the same words in the same cycles. This audit agrees with the ecosystem in all 12 comparisons, and B10 needs fewer cycles in each of them.

| Cycles of the core / cycles of B10 | flat, hop 32 | flat, hop 64 | gap, hop 32 | gap, hop 64 |
|---|---|---|---|---|
| B0 | 1,505× [1,487, 1,524] | 1,644× [1,619, 1,657] | 107.11× [105.40, 109.71] | 173.39× [172.20, 176.80] |
| B1 | 32.51× [32.51, 32.51] | 35.58× [35.58, 35.58] | 5.159× [5.159, 5.159] | 6.466× [6.466, 6.466] |
| B2 | 18.33× [18.32, 18.33] | 22.61× [22.61, 22.61] | 4.903× [4.903, 4.903] | 6.101× [6.101, 6.101] |

The primary comparison here is B2 on flat hop 32. B0 multiplies in software, so its cycles depend on the data and its intervals are wide.

**Consequence.** G10b keeps its verdicts. The claim map has a row for these cells (C24). LAB04 is a row of the ecosystem's matrix, so the ecosystem decides on it.

**Board runs of all six cores (added the same day, BOARD_MEASURED, `evidence/runs/lab04_board_audit_20261223T085040Z_5a465c/`).** The ecosystem ran the 720 programs of the simulations on the PYNQ-Z2 (run `lab04-board-20261223T084854Z-57f608fc`, commit ca9d6b4), B5 at 40 MHz and the others at 50 MHz.
This audit compares its archived records with the simulated traces: all 567,720 status writes have the same word in the same cycle, and every run ends in the same way. So the cycles above also hold on the board.
- B10 did not run again. On this board it ran on 2026-12-21 for flat hop 32 only, with the cycles of its frozen records (`benchmarks/g10b/G10B_REPORT.md`). For the other three cells its cycles come from simulation only.
- The memories are block RAM with one cycle of delay, as in the simulation. The FPGA clocks say nothing about the speed of these cores in a chip.
