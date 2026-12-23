# CLIC interrupt controller for H2T (P9, ADR-0041)

A copy of the H2T core with preemptive interrupt levels, vector table and `mnxti`. Off after reset; then the core behaves as H2T in
every cycle. The finished H2T does not change. Evidence class SIM; area and timing SYNTH, before placement. Not built for an FPGA.

## Result

| Cycles from the interrupt line to the first instruction of its work (mean) | PLIC, nesting in software (H2T) | CLIC, `mnxti` | CLIC, vectored |
|---|---|---|---|
| One interrupt | 185.5 | 90.5 | **66.5** |
| While a handler of a lower level runs | 185.4 | 90.6 | 66.6 |
| Next interrupt, already waiting when a handler ends | 150 | **28** | 126 |
| Whole interrupt without its work | 318 | 176 | 126 |

Every handler lets higher levels in and saves only the registers that its version needs. Tail chaining through `mnxti` skips one restore and one save.

| Cost (core alone, sky130, TT) | H2T | With CLIC |
|---|---|---|
| Cell area (µm²) | 367,187 | 381,097 (+3.8 %) |
| Flops | 3,238 | 3,420 |
| Setup slack at 40 ns (ns) | 26.61 | 25.03 |

## What it implements

Rules: RISC-V Fast Interrupts, tag v0.9 (2024-06-28), `src/clic.adoc`, Smclic and Smclicshv. The later text of that repository describes
another design and is not used.

- 12 interrupts: 3, 7, 11 (software, timer, external), 16 (software only), 17 to 24 (the eight PLIC sources). All go to M-mode.
- `clicintctl` has 4 bits (parameter `CTLBITS`; 2 and 8 are tested too), split into level and priority by `mcliccfg.mnlbits`.
- Level or edge, both polarities, vectored or not, for each interrupt. Threshold `mintthresh`. Scratch swaps `mscratchcsw`, `mscratchcswl`.
- Registers behind `miselect`, `mireg`, `mireg2`: 0x1000 + n control and attributes, 0x1400 pending and enable, 0x14A0 `mcliccfg`.
- The vector table is read through the instruction port with `minhv` set; `mret` with `minhv` set reads the entry again.
- **On:** CSR 0x7C1 bit 0, then `mtvec` mode 3. With bit 0 clear all new CSRs are illegal, as in H2T.

Choices where the text leaves room: `mtvt` is aligned to 128 bytes, `mnxti` accepts `csrr`, `csrrs`, `csrrsi`, `csrrci`, `mintthresh` becomes 0 on an
`mret` to U-mode, and an interrupt switched from edge to level shows its line again at once.

## Checks

| Check | Result |
|---|---|
| Random programs against the Python model `cosim/model.py`: every retirement, trap, CSR state, and that no interrupt comes late or early | 2,000 programs, 13,025,160 events, 0 differences |
| The model itself, on unchanged H2T | 400 programs, 916,104 events, 0 differences |
| 11 cases with results written by hand (order, preemption, threshold, pulses, chaining, table fault, ...) | all pass |
| CLIC off against H2T, cycle by cycle | 600 programs, 1,212,336 trace lines, identical |
| 16 H2T test suites on this core with CLIC off | all as on H2T |
| 17 broken copies of the RTL | all found |

`arch` and `isa` return an error on H2T itself (tests without a reference or too large, and five old H2 cases). There every single result has to
equal that of H2T (`h2t_reference.json`).

Not covered: SoC-level tests with CLIC on other than the latency bench, layout, FPGA. Software that uses it needs a new target contract.

## Files

`rtl/`: `h2t_clic.sv` and the four H2T files that change. `run.py`: receipt; it calls `all.sh` (5 minutes) and needs `regress.py clic` (10 minutes) first.
`programs.py`, `directed.py`, `mutants.txt`, `latency.py` with `tb_latency.sv`. Shared with the next variants: `cosim/`, `on_variant.py`, `regress.py`, `synth.sh`.
Result: `evidence/runs/p9_clic_20261223T145803Z_c08d81/results.json`.
