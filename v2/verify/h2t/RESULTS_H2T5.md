# H2T-5 | PYNQ-Z2 interrupt timing, 2026-12-19

**Timing remains open.** The last completed route is `b8d684a` (build 2),
WNS −1.579 ns, WHS +0.007 ns. The third revision passed simulation and
the control and PMP checks but did not reach synthesis.

Base `9926a4e80f1fc5a87dd99d44a382b9b767a181db`, worktree `wt-h2t5`.
See [architecture v0.5.0](../../spec/h2t_arch.md) §§5.1, 6.2 and
[ADR-0032](../../docs/research/ADR/ADR-0032-h2t1-core.md). Receipt names below
are relative to `v2/evidence/runs/`. Timestamps in those names are UTC.

## ROUTED baseline

Read `../fault-v/v2/fpga/h2t_board/out/H2T_K4_75/timing.rpt` from disk.
Vivado 2022.2 reports one failing clock group, clk_fpga_0, period 13.000 ns.
Setup WNS −4.961 ns, TNS −10,274.062 ns, 4,334 of 31,139 endpoints failing.
Hold WHS +0.040 ns, THS 0. The build dictionary sums rounded path slacks
to −10,274.044 ns. The report limits setup detail to five endpoints, all
from thr[0] to mtvec CE (bits 22, 11, 23, 25, 30). The first has 17.355 ns
data delay including 14.047 ns routing. Bits other than 22 have −4.792 ns slack.

To distinguish the remaining groups, reopened the same build's
`impl_1/board_wrapper_routed.dcp` and ran `get_timing_paths -delay_type max
-max_paths 100000 -slack_lesser_than 0` (default one path per endpoint).
Grouped by launching register family, ignoring bit and replica suffixes.
The destination shown is the worst in each family. Receipt `h2t5_sta_20261219_a01`.

| Launch | Worst destination | Endpoints | Levels | WNS ns |
|---|---|---:|---:|---:|
| PLIC thr | CSR mtvec CE | 2785 | 23 | −4.961 |
| CPU ir | CSR snapshot CE | 284 | 21 | −3.746 |
| Accelerator state | DMEM bank 6 WEA | 436 | 14 | −3.033 |
| Dot engine i | Scratch bank 0 WEA | 521 | 18 | −1.874 |
| Custom product | rsp_result D | 30 | 11 | −1.624 |
| Sequencer st | DMEM bank 6 address | 190 | 5 | −1.523 |
| Custom op_hold | product A | 20 | 3 | −1.197 |
| DMEM bank 4 | Dot engine p2 D | 15 | 12 | −0.724 |
| CPU request slice dmem_req_addr | Scratch remaining CE | 34 | 12 | −0.660 |
| Sequencer in_r | slot_hi CE | 19 | 14 | −0.314 |

## SIM

Used `H2T_STAGE=h2t5` and `../venv/Scripts/python.exe -B v2/verify/h2t/<suite>`.
The checkout's core3 had nine tests and no latency case. Added test_latency
with two FIFO source 3 cases. All times below are observed rising edges in
the core3 xsim log. The test checks exact differences and the cause, preceding
instruction, claim ID and popped word.

| Case | Push | Live | Enabled MEIP | Retire | Trap | Vector request accepted | Elapsed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stalled WFI | 300 | 301 | 302 | 302 | 303 | 304 | 4 |
| Divide | 133 | 134 | 135 | 156 | 157 | 158 | 25 |

The push coincides with retirement before DIV, so the core starts DIV on
the last fetch edge before MEIP. This attains the no-wait bound of 23 + 2.
The four-cycle WFI path isolates the fixed latency. Neither case claims to
saturate the conservative sum `max(C_job, U_tx) + D_max + 4` for arbitrary jobs.

### Build 1

| Suite | Result | Receipt |
|---|---|---|
| core.py | 11/11 | h2t5_core_20261218T163359Z_7972a0 |
| core2.py | 15/15 | h2t5_core2_20261218T163419Z_cef0fe |
| core3.py | 10/10 | h2t5_core3_20261218T163340Z_022df2 |
| core4.py | 4/4 | h2t5_core4_20261218T163436Z_3c04ca |
| core5.py | 11/11 | h2t5_core5_20261218T163457Z_a7cb6b |
| run.py soc | PASS C08, H2 = H2T 258,532 cycles, 144 identical words, 12/12 hops | h2t5_soc_20261218T163517Z_e11721 |
| run.py cert | PASS B9, H2 = H2T 668,298 cycles, 12/12 exact, identical OUT/MACS/END | h2t5_cert_20261218T163606Z_7100e2 |
| run.py directed | PASS H2T 6/6, H2 fails all six as expected | h2t5_directed_20261218T163704Z_7040d7 |

### Build 2

Added a simultaneous CLINT/PLIC register test and an every-edge MEIP check.
The extra `--slice` run sets CPU_REQ_REG and CPU_REQ_DEC as on the board.
It also measures 4 and 25 cycles (300→304 and 135→160).

| Suite | Result | Receipt |
|---|---|---|
| core.py | 11/11 | h2t5_core_20261218T164729Z_14a8f1 |
| core2.py | 15/15 | h2t5_core2_20261218T164748Z_505beb |
| core3.py | 11/11 | h2t5_core3_20261218T164714Z_af068a |
| core3.py --slice | 11/11 | h2t5_core3_slice_20261218T164658Z_d0d639 |
| core4.py | 4/4 | h2t5_core4_20261218T164804Z_db74de |
| core5.py | 11/11 | h2t5_core5_20261218T164823Z_c254b3 |
| run.py soc | PASS 12/12, 258,532 cycles both | h2t5_soc_20261218T164843Z_ddc44d |
| run.py cert | PASS 12/12, 668,298 cycles both | h2t5_cert_20261218T164932Z_02540c |
| run.py directed | PASS 6/6 H2T, expected 0/6 H2 | h2t5_directed_20261218T165034Z_94a27d |

### Third revision

| Suite | Result | Receipt |
|---|---|---|
| core.py | 11/11 | h2t5_core_20261218T170313Z_345a75 |
| core2.py | 15/15 | h2t5_core2_20261218T170331Z_5e040b |
| core3.py | 11/11 | h2t5_core3_20261218T170258Z_9f18c4 |
| core3.py --slice | 11/11 | h2t5_core3_slice_20261218T170243Z_3e8e9e |
| core4.py | 4/4 | h2t5_core4_20261218T170346Z_baf3cd |
| core5.py | 11/11 | h2t5_core5_20261218T170402Z_1bc04c |
| run.py soc | PASS 12/12, 258,532 cycles both | h2t5_soc_20261218T170419Z_61d317 |
| run.py cert | PASS 12/12, 668,298 cycles both | h2t5_cert_20261218T170502Z_7dd259 |
| run.py directed | PASS 6/6 H2T, expected 0/6 H2 | h2t5_directed_20261218T170559Z_5c426f |
| pmp.py | 50,000 cases, 20,627 denied, zero mismatches | h2t5_pmp_20261218T170231Z_a3461d |

## Formal

Ran `v2/verify/formal/h2tN/run_h2tN_formal.sh` without task filters in
Ubuntu-D, one container at a time, 3000 MiB combined RAM and swap.

* H2T-3 `h2t3_formal_20261218T163232Z_213ae6`. ABC PDR PASS
  for P1–P5 and Q1–Q4. P3 now requires exact equality to the previous
  edge's independently computed eligibility reduction, cleared on reset.
  Only the initial unconstrained flop value is excluded. Same-cycle equality
  contradicts §6.2 on transitions. No bus or source-stability assumption
  was added. P1, P2, P4, P5 and IO are unchanged. ABC BMC3 depth 10 caught
  mut_tie at P2 frame 6 and mut_w1c at Q3 frame 7.
* H2T-4 `h2t4_formal_20261218T163255Z_c647f8`. Bounded PASS for S1
  (20 frames), S2 and S3 (3 each, arbitrary-state steps), S4 (131),
  S5 (32), cert_latency and S5cert (24 each). Expected FAIL for
  mut_busy (frame 4 of depth 6) and mut_mask (frame 6 of depth 10).
  Same abstractions and depth limits as [H2T-4](RESULTS_H2T4.md).
* Additional ABC PDR PASS `h2t5_control_20261218T164153Z_7b67fa`.
  Compared all 33 FSM output ports with the base revision after reset.
  The instruction register loads arbitrary data on ir_we, with CSR, MRET
  and WFI decoded from it. Other controls and bus inputs are shared free
  inputs. Also proved local csr_commit equivalent to CSR and original
  instr_done. This checks the control refactor with identical IRQ inputs.
  P3 separately checks the intentional IRQ timing change.
* Build 2 control proof `h2t5_control_20261218T164748Z_73772f`,
  ABC PDR PASS. Extended the comparison to check CSR commit excludes
  fault, IRQ and MRET. With arbitrary instruction class and size held
  with the instruction, the captured store direction and size match
  decode at preflight, issue and store wait.
* Third revision `h2t5_control_20261218T170303Z_968990`, ABC PDR PASS.
  Compared the actual PMP checker against the base checker on arbitrary
  identical inputs. Also checked the staged word address and permissions
  against PC in FETCH and the address result in MEM_CHECK. This control
  harness models PC and data-address updates with free next values and
  the FSM's enables. It does not prove the full CPU or the SoC arbiter.
  The H2T-3 and H2T-4 formal inputs were unchanged across all three
  revisions, verified against the receipt hashes.

## ROUTED builds

Ran from Git Bash, one implementation at a time, using Vivado 2022.2.

```sh
bash v2/fpga/h2t_board/run_build.sh H2T5_K4_75 75 v1_zmmul_p CAND_ID:4 CPU_REQ_REG:1 CPU_REQ_DEC:1
```

The first launch stopped at create_bd_design with Common 17-217, failed to
load ipintegrator. No implementation started. Preserved
`v2/fpga/h2t_board/failed_starts/vivado_H2T5_K4_75_ipintegrator.log`.
Retried once. Reports and bitstreams are local under
`v2/fpga/h2t_board/out/<tag>/`. These are implementation results only.

All tags use FCLK0 76.923080 MHz. TNS below uses timing.rpt, with the
rounded-path sum and input/output hashes in `h2t5_sta_20261219_a01/<tag>/meta.json`.

| Tag | WNS ns | TNS ns | Setup failures | WHS ns | LUT | FF | BRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H2T_K4_75 baseline | −4.961 | −10274.062 | 4334 | +0.040 | 15740 | 8578 | 14 | 25 |
| H2T5_K4_75 | −2.501 | −1992.307 | 1423 | +0.036 | 15714 | 8641 | 14 | 25 |
| H2T5_K4_75_b2 | −1.579 | −273.059 | 386 | +0.007 | 15929 | 8656 | 14 | 25 |

1. Registered MEIP, removed redundant FSM gating and decoded CSR commit
   locally. No worst failing path per endpoint launched from PLIC. Of the
   remaining endpoints, 1161 launched from IR, worst bit 31 to PMP address
   CE through store preflight and trap control (18 levels). Request slice
   address to DMEM WEA accounted for 48 (−1.069 ns), engine b_row to DMEM
   WEA 211 (−1.002 ns), accelerator src_b to state two (−0.090 ns) and
   sequencer hi to hi one (−0.043 ns).
2. Captured store controls in decode, removed trap priority from unrelated
   CSR enables, registered controller hits in the existing slice and compared
   global engine bank indices. No clock or constraint changes.
   The route missed setup from FSM state through fetch address selection,
   PMP and trap data into mtval[6] (17 levels, 297 endpoints in this
   launch family). Other groups were DMA state to scratch WEA (17,
   −0.880 ns), dot engine i to scratch WEA (62, −0.733 ns), sequencer
   in_r to slot_hi (8, −0.214 ns) and DMEM to engine p2 (2, −0.059 ns).

Both routed builds have zero hold violations and zero DRC errors or
critical warnings. Both fail setup. Build 2 uses 29.94% LUT, 8.14% FF,
10.00% BRAM and 11.36% DSP. No board execution or timing sign-off.

### H2T5_K4_75_b3 startup failure

The third revision stages PMP inputs, parallelizes priority selection
and simplifies arbiter request and memory address logic. Ran the same
command with tag `H2T5_K4_75_b3`. Both starts failed at create_bd_design
before synthesis. Vivado reported unreadable installation scripts,
although both files were present when checked from PowerShell. Kept the
logs under `v2/fpga/h2t_board/failed_starts/`.

| Launch | Diagnostic | Log |
|---|---|---|
| Initial | BD 41-68, clkrst.tcl | vivado_H2T5_K4_75_b3_clkrst.log |
| Single retry | BD 41-69, AXIMM/busdef.tcl | vivado_H2T5_K4_75_b3_retry_busdef.log |

Stopped at the retry limit. There is no WNS, WHS, utilization or bitstream
for this revision. The simulation and proof receipts predate the split
into two commits and identify their exact inputs by SHA-256.

## Verification and FPGA timing by Claude (2026-12-19)

### Rerun on the final revision 3127b7f

- Full simulation regression `regress_h2t5.ps1` (H2T-4 list + core5): all PASS; C08 258,532 and B9 668,298 cycles
  (equal to H2); isa rc = 1 only from the 5 frozen directed cases (div, divu, rem, remu, csrrw), random 0 mismatches;
  arch 40 PASS / 15 NO_REFERENCE / 7 BUILD_FAIL, per-test identical to H2T-4. Receipts `h2t5_*_20261218T18*`.
- Formal: H2T-3 PLIC/IO PASS, both H2T-3 mutants caught (`h2t3_formal_20261218T180124Z_13f19c`); H2T-4 S1-S5,
  S5cert, cert_latency PASS, both mutants caught (`h2t4_formal_20261218T180136Z_bf332e`). P3 was restated for the
  registered MEIP (meip equals last edge's eligibility on every edge), not weakened.

### PYNQ-Z2 builds of 3127b7f (`v2/fpga/h2t_board/run_build.sh <tag> <MHz> v1_zmmul_p CAND_ID:4 CPU_REQ_REG:1 CPU_REQ_DEC:1`)

| Tag | FCLK0 | WNS / WHS (ns) | TNS (ns) | Pass |
|---|---:|---|---:|---|
| H2T (pre-H2T-5) K4_75 | 76.92 | -4.961 / +0.040 | -10,274 | no |
| H2T5_K4_75_c3 | 76.92 | -1.153 / +0.034 | -187.8 | no |
| H2T5_K4_71 | 71.43 | -0.563 / +0.019 | -28.95 | no |
| H2T5_K4_66 | 66.67 | -0.107 / +0.012 | -0.192 | no |
| **H2T5_K4_62** | **62.50** | **+0.182 / +0.025** | 0 | **yes**, DRC 0 errors, LUT 29.34 %, FF 8.14 %, BRAM 10 %, DSP 11.36 % |

Remaining limiting paths at 75 MHz: the 16-entry PMP match (u_csr pmp_addr -> pmp_word / mtval / pc). Closing those
would need a pipelined PMP check, which adds a cycle to memory accesses and breaks halt-mode cycle identity with H2, so
it is not done. H2T FPGA target proposal: 62.5 MHz (FCLK0 = 1000 MHz / 16), K4 configuration.
Bitstream sha256 `0a11ddc056c1b40bbd59f38f25c40ea780c4b18522799673ab23b3b1b49c6485`, HWH sha256 `5ab87905f21b95de3d0701f3ba1cf33c166f04628ddc36a3bca0a0201c60c7ac` (files not committed; reports in `v2/fpga/h2t_board/out/H2T5_K4_62/`).
Seven Vivado start failures (create_bd_design / IP init reading install files, `failed_starts/`) are environmental;
each retry of the same command succeeded or failed independently of the design.
