# Changelog

## After 2.0.0

- Receipt of the 2.0.0 archive (EV-G12-REL).
- Two outdated statements corrected: `benchmarks/g10b/README.md` (the registry is frozen and the runs are done; one test expects the state before the freeze) and `bringup/README.md` (the management firmware is compiled). No code and no number changes.
- P9 (ADR-0041), first item: FreeRTOS V11.3.3 runs unmodified on H2T in simulation (`p9/freertos/`, EV-P9-RTOS).
- P9, second item: clock gating of the H2C core, proved equal to the plain netlist (`p9/clockgate/`, EV-P9-CG): 23 % less power before placement, 71 % without the SRAM macros. A netlist study, no layout. Nothing of H2T, H2C or 2.0.0 changes.
- P9, third item: built-in self test and scan compression around the finished H2 netlist (`p9/lbist/`, EV-P9-LBIST). The self test finds 97.50 % of the stuck-at faults in 0.33 s at 25 MHz; compressed patterns need 24.3 times less data than plain scan and lose 0.0002 points of coverage. 583 of 583 injected faults give the predicted signature. Before placement.
- P9, fourth item: CLIC interrupt controller for H2T with preemption, vector table and `mnxti` (`p9/clic/`, EV-P9-CLIC). An interrupt reaches its work after 66.5 cycles instead of 185.5 with software nesting; the core grows by 3.8 %. Off after reset, then equal to H2T in every cycle. Simulation and synthesis only.
- P9, fifth item: debug support for H2T (`p9/debug/`, EV-P9-DEBUG): JTAG port, debug module, two triggers. Unmodified OpenOCD and GDB load a program, set breakpoints and watchpoints and step through it on the simulated chip. 59,834 halts at random times, all precise. Without a debugger equal to H2T in every cycle; 10.5 % of the core area. Simulation and synthesis only.
- P9, sixth item: S-mode and Sv32 virtual memory for H2T (`p9/smode/`, EV-P9-SMODE): trap delegation, page tables read by hardware, TLB of 8 entries, page faults. 53 of 53 applicable riscv-arch-test tests equal Spike, 2,000 random programs equal the model. The core grows by 11.6 %. Off after reset, then equal to H2T in every cycle. Simulation and synthesis only.
- P9, seventh item: a pipelined CPU core with the instruction set of H2T (`p9/pipeline/`, EV-P9-PIPE). The G10 firmware that runs on the CPU alone needs 3.0 to 3.7 times fewer cycles, with the same instructions executed; the engine configurations B6 to B10 need 9 to 23 % fewer. 81 of 81 riscv-formal checks pass (bounded). Core area +4.7 % before placement; the FPGA clock would be 7 % lower.
- P9: all seven items are done, overview in `p9/README.md`. Out-of-context FPGA runs of H2T and four versions (EV-P9-FPGA): debug support fits at 62.5 MHz; S-mode (61.9 MHz), the pipelined core (59.0 MHz) and CLIC (44.9 MHz) do not. No bitstream, no board run.

## 2.0.0 (2026-12-23, first published version)

The owner approved the publication on 2026-12-23: the branch `main` (moved forward, nothing overwritten) and the release `v2.0.0` on GitHub. The folders of 1.0 stay as they are.
The content is that of rc1 to rc5 below, and:

- The start page of the repository covers 2.0 next to 1.0, with an architecture figure, the speedups (both drawn by `scripts/readme_figures.py`, the speedups from the evidence files) and a picture of the H2C layout. This folder has a `README.md`.
- A scan of the whole repository: tables of `evidence/INDEX.md` that GitHub did not show, one link to a receipt that was not kept, and broken links and tables in the notes of 1.0 under `docs/`. No number changes.
- The ecosystem's board runs of B0 to B5 are audited: 720 of 720 equal the simulation (BOARD_MEASURED, EV-LAB04-BOARD, commit ca9d6b4 there).
- `NOTICE.md` names the PTB-XL weights and the two files from the Caravel template (Apache-2.0); the text of that license is in `LICENSES/`.

## 2.0.0-rc5 (2026-12-23, local release candidate, not published)

### Added
- Board run of the fixed firmware (ADR-0038) on both approved targets: 33 of 33 jobs each as expected, one of them past 2^32 samples (BOARD_MEASURED, EV-FW2-BOARD). Programs in `verify/fw2_board/`.
- `benchmarks/lab04_audit/`: independent audit of the ecosystem's LAB04 run, three standard RISC-V cores against B10 on 30 ECG patients (SIM, EV-LAB04-AUDIT, ADR-0040). Primary comparison, CV32E40P + XPULP: 6.364× [6.363, 6.364]. Not faster: B5 on gap hop 32 (1.001×). The three modes of the 1.0 chip on the same cells, outside LAB04: B10 is faster in 12 of 12, 18.33× [18.32, 18.33] against the DOT4 engine on the primary cell.
- H2C: the signed-off core netlist equals the one that the wrapper proof reads, apart from fill cells, and the SRAM layout equals the released macro without one isolated strip of metal 2 (EV-P5-H2C-IDENTITY).

### Unchanged
- RTL, firmware, compiler, bitstreams, both target manifests and all sign-off results.

## 2.0.0-rc4 (2026-12-23, local release candidate, not published)

### Fixed
- Firmware `runtime/fw2`: the sample counter is right for every model shape the compiler accepts, however long the stream runs (ADR-0038, commit adf656b). Before, a number of frames or a total stride
  that is not a power of two needed a restart of the core before 2^32 samples. No trained model has such a shape, and no existing firmware image changes (222 builds compared).
  49 of 49 regression tests as expected (SIM); not run on the board.

### Changed
- Both target manifests issued again at adf656b with the owner's approval. Hardware, bitstream, ISA and ABI are unchanged.

### Added
- `verify/soc/fw2_long.py`: the firmware source over the whole range of its counters, on a PC with a model of the sequencer. Part of `fw2_regress.py`.
- `verify/soc/fw2_shapes.py`: the same for random model shapes; 284 of 284 accepted shapes are right.

## 2.0.0-rc3 (2026-12-23, local release candidate, not published)

### Fixed
- Firmware `runtime/fw2`: `-DFAST_GAP` builds are right after 2^32 samples of one stream (ADR-0038, one line, commit 161d78a). 42 of 42 regression
  tests as expected (SIM); not run on the board. These builds take 102 cycles per hop more (0.3 %). All other builds are byte-identical.

### Changed
- Both target manifests (fv2-pynq-k4_75, fv2-pynq-h2t-k4_62) issued again at 161d78a with the owner's approval. Hardware, bitstream, ISA and ABI are unchanged.
- H2C is final (ADR-0039): core so3, wrapper ws3, pin map and power-on pad modes approved. `asic/h2c/check_pinmap.py` compares the pin map with the RTL and the pad modes.

### Added
- `verify/soc/fw2_regress.py`, the whole firmware regression in one command (about 5 minutes).
- OEB check and electrical rule check of the Caravel wrapper (`asic/h2c/wrapper/precheck/`, cvc_rv 1.1.7 built without root rights). The OEB check passes, so 13 precheck checks pass and the same two fail.
- Magic rule check of the Caravel wrapper, ChipFoundry's optional check: 2 markers of metal 4 beside the PDK's abstract of an SRAM, none with the SRAM as drawn. The latch-up tap distances have no marker.

### Known limits (fixed in rc4)
- Two model shapes that no trained model of the project has still need a restart of the core before 2^32 samples (ADR-0038).

## 2.0.0-rc2 (2026-12-23, local release candidate, not published)

### Added
- H2T core (machine and user mode, PMP, CLINT, PLIC, divide) with its own board target fv2-pynq-h2t-k4_62.
- H2C: the H2T core as a Caravel user project. Routed, timing repaired and signed off at 25 MHz TT: core so3, wrapper ws3 (ROUTED).
  Formal equality from RTL to the wrapper netlist. Gate-level speech run with power, IR and electromigration on the routed core,
  and the same run with cell and wire delays at three corners.
  ChipFoundry precheck on the wrapper: 12 checks pass, two fail because of the OpenRAM macros (no longer accepted; one contact rule inside them).
- Stuck-at test pattern generator with an independent check in Icarus Verilog; H2D 99.35 %, H2C 99.33 % fault coverage.
- The original 1.0 CNN on the 2.0 SoC: 11,304 to 852 cycles, identical outputs (SIM).
- G10b: third domain (PTB-XL ECG), 18.69x, exact on the board over 274,750 windows.
- `FINAL_REPORT.md`.

### Fixed in the sign-off flow
- Dummy fill: LI selection of the interlayer DRC deck, density correction with a spacing guarantee, fill outside the die removed.
- Early timing uses the wire resistance of its own RC corner.
- Gate-level runs with delays: xsim 2022.2 ignores wire delays without a message. They now move into the receiving cells and every run
  measures three clock buffers. The H2 runs of 2026-12-17 were repeated; the results are the same.

### Known bug, not fixed in rc2 (fixed in rc3)
- Firmware built with `-DFAST_GAP` gives wrong classes without an error after 2^32 samples of one run (99.4 h at 12 kHz). ADR-0038 has the
  reproduction, a verified one-line fix and the workaround (restart the core before that point). The files are pinned; the owner decides.

### Negative results kept
- H2C core sign-off so2 and the wrapper sign-offs ws1 (unused pins without a via) and ws2 (supply rings not connected) failed and stay in `evidence/runs/`. G10b-J NOT_SUPPORTED (0.84x).

## 2.0.0-rc1 (2026-12-17, local release candidate, not published)

Fault-V 2.0 "Diamond" relative to the 1.0 baseline (`78ac5da`). Every result keeps its evidence class (SIM,
THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED, ASIC_ESTIMATED); PASS rows are self-assessments until the independent
review of G11. Status of every row: `docs/acceptance/ACCEPTANCE.csv`; summary: `STATUS.md`.

### Added
- 2.0 SoC: hardware streaming state engine (sequencer, rings, layer table, DOT4 descriptor engine), ABI v1, compiler
  `tools/fv2c.py`, firmware `runtime/fw2` (G5-G7).
- PYNQ-Z2 board target fv2-pynq-k4_75 (G8, BOARD_MEASURED; 75 MHz met, 100 MHz not).
- G10 frozen benchmark: 1,992 records, R01/R05 SUPPORTED, R02/R03/R04 NOT_SUPPORTED; board run of the primary cell.
- H2 ASIC (sky130, ROUTED sign-off so2, G9): DRC/LVS/antenna 0, setup/hold clean at 25 MHz on 3 RC corners,
  40 MHz met, 50 MHz not; EM screen, fill, IR, identities, floorplan trials, equal-area comparison (E49).
- H2T-0: latent sequencer/MMIO fixes in a separate tree `rtl/h2t/` (H2 unchanged); spec `spec/h2t_arch.md` v0.3.3.
- Release checker `scripts/release_check.py` (audit/build/verify) with tests.

### Negative results kept
- G0 C2 NO_GO; G1 primary model -3.5 pp on test (target <= 2 pp); G8 100 MHz not met; R02-R04 NOT_SUPPORTED;
  R07 H-P rejected (1.42x head cost); H2 per-area behind CV32E40P on some small-hop GAP cells; SS corner fails at
  25 MHz (P3, to be repaired on H2T).

### Open
- Closed in rc2 to rc4, except silicon: no tape-out, no measurement.
