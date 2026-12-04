# ADR-0018: Host CPU for Fault-V 2.0 (G3, E18)

- **Date:** 2026-12-04
- **Status:** ACCEPTED (engineering decision under the human's standing "follow your recommendation"; it does not change the competition entry's identity, see §4)

## 1. Candidates (all measured; nothing assumed)

| ID | Core | ISA used by the firmware | Source |
|---|---|---|---|
| C-v1 | Fault-V 1.0 multi-cycle FSM core | RV32I + DOT4ACC/MAC16/RQNT8 (B1) | `final/design/rtl`, read-only |
| C-zm | C-v1 + Zmmul (MUL/MULH/MULHSU/MULHU) | RV32I_Zmmul, plain C (B3) | `v2/rtl/v1_zmmul` |
| C-pico | PicoRV32 ef203c2b, B4 configuration (fast MUL, DIV, barrel shifter, dual-port regfile) | RV32IM, plain C (B4) | `external/picorv32` |

All firmware variants use the same C source structure (`fv2_fw_b1.c`; `-DPLAIN_C` replaces the custom instructions with C). They run the same fault9_v1 models, the same input stream, hop 128 and 16 windows, and every window's class is checked against the oracle.

## 2. Evidence

**Correctness of C-zm (E17, E19).**
- Random ISA differential vs the independent ISS: 30 programs, 10,174 retired instructions, 1,226 of them MUL-family, 0 mismatches. Negative controls fail as required (a MULHSU mutant; MUL on the 1.0 core).
- 10 directed cases (`verify/isa/directed.py`), all PASS: DIV/DIVU/REM/REMU, FENCE.I and CSR trap ILLEGAL; MUL to x0, dependent MUL chains, MUL→store→load→MULHU, extreme operands.
- Full 1.0 regression suite on C-zm (boot/reset, loader error priority, arbiter, SRAM banks, 744 streaming runs): all PASS, and both stream CSVs are **byte-identical** to 1.0. Adding Zmmul changed no cycle of any non-MUL program.

**Area / timing (OOC place and route, xc7z020, 10 ns, memories outside; `fpga/g3_cpu_ooc/`).**

| Core | LUT | FF | DSP | WNS @10 ns | Fmax (OOC) | Critical path |
|---|---|---|---|---|---|---|
| C-v1 | 2,556 | 1,559 | 6 | −7.742 ns | ~56 MHz | `custom_exec` FSM → `rsp_result` (MAC16/RQNT8 multiply + round in one cycle) |
| C-zm | 2,734 (+7%) | 1,559 | 18 | −7.698 ns | ~56 MHz | same path; Zmmul is not critical |
| C-pico | 1,433 | 844 | 4 | +3.259 ns | ~148 MHz | — |

**Cycles per window (SIM, steady-state median, CWRU fault9_v1, hop 128).**

| Mode | C-v1 / B1 | C-zm / B3 | C-pico / B4 |
|---|---|---|---|
| GAP, stream (ring reuse) | **276,487** | 795,194 | 608,113 |
| flat, stream | **358,877** | 1,185,413 | 927,113 |
| GAP, dense | 1,946,377 | 6,702,363 | 5,169,145 |
| flat, dense | 2,033,079 | 7,045,130 | 5,412,468 |

**Time per window at each core's own OOC Fmax** (indicative only: an OOC core is not an SoC):
- GAP stream: C-v1 4.9 ms, C-zm 14.1 ms, C-pico 4.1 ms.
- flat stream: C-v1 6.4 ms, C-zm 21.0 ms, C-pico 6.3 ms.

## 3. Findings (including the unfavourable ones)

1. On the same core, the custom DOT4/MAC instructions are worth 2.9–3.3× over Zmmul plain C (B1 vs B3). This is the cleanest measure of the 1.0 custom-ISA contribution, and it is larger than the cost model in G0 assumed.
2. **At its own clock, a small third-party RV32IM core (PicoRV32) matches the 1.0 custom-ISA core per window.** The 1.0 advantage in cycles (2.2–2.6×) is cancelled by a 2.6× Fmax gap. The 1.0 core's critical path is the single-cycle multiply-and-round in `custom_exec`, not the base pipeline. This is a negative result for the 1.0 design and is recorded as such.
3. PicoRV32 at about 4.1 ms per window is already inside the hop-128 real-time budget (10.7 ms at 12 kHz). So the claim "a custom CPU is needed for real time" is **not** supported at this model size. The 2.0 claim must rest on the hardware state engine and feed (G2/G5), not on the CPU.

## 4. Decision

- **Host CPU for 2.0: C-zm** (own core plus Zmmul). Reasons: continuity of the competition entry (self-designed RISC-V core, H0/H1 evidence), cycle-identical regressions, and plain C can now use hardware multiply for control code (ring index arithmetic, which cost about 17% of cycles in 1.0).
- **Required follow-up (G4):** split the `custom_exec` multiply/round into two pipeline stages, or move the remaining MAC16/RQNT8 work onto the descriptor engine. Fmax must be re-measured. Until then, no wall-clock claim may use the 1.0/C-zm core's cycle counts at a clock above 56 MHz (FPGA OOC) or 25 MHz (sky130 sign-off).
- **C-pico stays as baseline B4** at its own Fmax in every wall-clock comparison. Choosing a third-party CPU for the entry would change the entry's identity. That is a human decision and is **not** taken here.

## 5. Limits

- OOC Fmax is per core, without SRAM macros or SoC interconnect.
- C-pico includes DIV, which C-zm does not. The firmware avoids division in the hot loop, but `__modsi3` calls in the ring code benefit C-pico. This is noted as a bias in C-pico's favour.
- No RVFI/formal proof of either core (E20 stays PARTIAL). The evidence is a differential against an independent ISS (SIM).
- The flat-model stream expects class 4 in all 16 windows, so its class check is weak; the GAP stream has two class-1 windows. Bit-exact logits are checked elsewhere (native C, E09), not in these CPU runs.
- B3 dense first ran into the testbench's 60M-cycle cap; `tb_fw.sv` now takes an optional cap (`FAULTV2_MAXCYC`, default unchanged), and the reruns used 200M. One rerun was first scored against the stale pre-ADR-0009 `fault9/` model by an operator error (14/16). The core output was `[4,4,1,4,...,1,...]` against an all-4 expectation from the wrong model. A full rerun against the `fault9_v1` model the firmware was built from gives 16/16 for both, and the run JSON was overwritten by that rerun (the misscored summary line is quoted here).
