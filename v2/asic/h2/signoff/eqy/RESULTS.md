# H2 P1 logical equivalence

The route comparison closed. RTL equivalence remains open. Counts below
are per partition. A failed or timed-out partition blocks the overall
proof even when the other partitions pass.

| Gold → gate | Proved | FAIL | Timeout | Total | Wall seconds |
|---|---:|---:|---:|---:|---:|
| RTL → s1, sequential | 683 | 79 | 70 | 832 | 622.8 |
| s1 → so2 | 178 | 0 | 0 | 178 | 332.2 |

## Reproduction

From the worktree root in PowerShell, run each case with the Windows venv.
Each invocation creates a new directory under `v2/evidence/runs/` and a matching
directory under `~/fv2_asic/` in Ubuntu-D. The latter keeps the generated
configs, partitions, strategy logs and any witnesses. The former keeps the
receipt, hashes, setup and driver logs, physical counts and partition results.
A baseline returns nonzero if any partition is open. A control succeeds only
when its targeted partition returns FAIL.

```powershell
foreach ($case in 'rtl','rtl_bad','route','route_bad','state','state_bad') {
    ../venv/Scripts/python.exe v2/asic/h2/signoff/eqy/run.py $case
}
../venv/Scripts/python.exe -B -m unittest v2.asic.h2.signoff.eqy.test_receipts
```

The launcher mounts the source tree read-only and writes to a fresh /job.
It pins LibreLane by digest, disables networking and uses Yosys 0.62. Since
the image lacks make and awk, the driver uses `eqy -m` and runs the generated
Yosys or SBY strategy files with eight workers. EQY's setup-only UNKNOWN
is expected. The proof verdicts come from the strategy logs and status files.

## Inputs and boundary

* `/work/design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v` has SHA256
  `dc2ab44da7565bd1b60c5c2bc8c0e4c084214f26c530e48b38e83451aed28ffa`.
* `/work/ppa/h2/p860x590k5r/signoff/so2/runs/so2/final/nl/fault_v_asic_top.nl.v`
  has SHA256 `da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c`.
* The checkout has `v2/asic/h2/config.json`, identical to the staged design
  config after line-ending normalization. The expanded s1 step config
  supplies the ordered 31 RTL files and the SRAM declaration. They match
  `design_h2/source_identity_s1.sha256`. LibreLane Yosys.Synthesis used slang,
  flatten, AREA 0 and no parameter overrides. The gold script uses the same
  top and four LibreLane defines, then generic `synth -flatten -noabc` and
  split nets. This shares Yosys elaboration and generic optimizations with
  synthesis, including FSM processing. It gives no independent validation
  of that common front end.
* Gate logic uses the sky130A sky130_fd_sc_hd TT 25 C 1.80 V Liberty functions.
  Both sides expose all 18 black-box SRAMs by instance name. Each read-data
  port is an arbitrary shared input. All macro inputs are comparison outputs.
  No SRAM behavior, timing or power behavior is proven.
* Matched and unmatched counts use top-level public IDs after preparation,
  excluding module headers and the boxed module definition. RTL gate auto
  names are hidden. Route and state jobs hide internals after exposing ports.
  Name counts and partition counts measure different things.

## Post-synthesis to so2

All 178 partitions passed in 332.2 s including 81.6 s setup. SAT induction
proved 156 and SBY ABC PDR proved 22 after the 60 s SAT limit. There were
22,088 matched IDs, zero unmatched on either side and zero open partitions.
The check pairs each of 7,292 flop instances by name and type family. It
compares 7,292 D, 7,292 CLK and three SET_B pins as well as top and SRAM
outputs of the comparison, for arbitrary corresponding Q values. The six
dfxtp_2 to dfxtp_4 changes have identical Liberty CLK, D and IQ semantics.
This establishes the same transition and output functions for equal state.

Only the following sky130_fd_sc_hd__ cells were stripped from so2.
All logic including ties, clock trees, delay buffers and other resizes stayed.

| Suffix | Instances |
|---|---:|
| decap_3 | 23,334 |
| decap_4 | 15,781 |
| decap_6 | 17,098 |
| decap_8 | 20,188 |
| decap_12 | 68,238 |
| fill_1 | 35,225 |
| fill_2 | 14,913 |
| tapvpwrvgnd_1 | 36,099 |
| diode_2 (antenna protection) | 3,940 |

Control `output5` changes one clkdlybuf4s25_1 to inv_1. SAT found
boot_error gold 0 and gate 1 (117.2 s including setup).

## RTL to post-synthesis

The sequential comparison groups matched bus bits and SRAM cones.
It uses SBY ABC PDR with EQY X propagation and a 40 s per-partition limit.
Gold X bits are don't-cares. The image lacks Yices, so `aigsmt none` disables
SMT trace conversion. ABC's FAIL verdicts remain failures.

There were 8,437 matched IDs, 11,551 gold-only and zero gate-only.
The extra RTL names include internal signals removed or aliased during
mapping. The 149 open partitions break down as follows.

* ABC reported FAIL for 32 fault_pc bits, 32 fault_addr bits, debug_status
  bits 0–2 and 9–12, halted, program_status, ram_rsp_data, u_dmem.busy,
  the group named u_scratch.banks.1.u_sram.clk1, u_seq.d0, u_seq.fw and
  u_seq.u_eng.q_head. Group names identify partitions, not individual
  failing pins.
* 70 jobs exhausted their budgets, including 23 custom high_term
  partitions, eight slot_hi, seven hi, five r_words and several multiply,
  arbitration, memory and control cones. See `summary.json` for each verdict.
* A partition counterexample need not be reachable from reset. For example,
  fault_pc.0 failed in frame 1. Its miter admits separate debug_status[2]
  and halted inputs although the top RTL aliases them. q_head.0 failed in
  frame 2. No full-design replay establishes the causes, so none of these
  failures is waived.

The s1 control ties D of dfxtp_2 instance `_123817_` high instead of
`_004519_`. SBY rejected the boot_error partition in 104.3 s including setup.
An earlier SAT-only probe accepted this very mutation (run `7c8e2eb`).
The cause remains unresolved. The corresponding baseline was stopped and
its sequential SAT results discarded. The route SAT checks have no internal
state and detected their own control.

## Additional RTL state comparison

The state job tests a proposed correspondence independently of the
sequential partitioning. It uses the same RTL and gate front ends.
Before dffunmap, it pairs the 7,292 flops in RTLIL serialization order.
6,269 Q expressions have the same spelling. Other pairs include aliases,
top ports and anonymous memory read registers. See `mapping.tsv` in the
WSL directory for the full hypothesis. Matching by order is a proposal
whose correctness depends on proving the resulting equations.

After dffunmap makes synchronous reset and enable explicit, the job
checks each pair's flop type, clock and asynchronous reset and replaces Q
with a shared input. It compares all D functions, top outputs and SRAM
inputs with SBY ABC PDR (60 s per partition). All 14,793 exposed names
match by construction. The comparison includes arbitrary, potentially
unreachable states. An open group does not identify a particular faulty
bit or establish a reachable RTL discrepancy. This check cannot close a
sequential failure by itself.

An initial group of 100 next-state bits containing the s1 mutation failed
on both designs (baseline `d8aee4b`, control `330d5c9`). The `nogroup` attempt
(`a260b0a`, `35dc9ae`) still grouped the bit. The reported state runs
keep all comparisons and omit that entire hundred from the grouping
rule, separating the single boot_error D bit `next3430` from its neighbors.

## Evidence directories

| Case | Directory under v2/evidence/runs |
|---|---|
| rtl | `p1_eqy_rtl_20261217T102501Z_e8ea7c8` |
| rtl_bad | `p1_eqy_rtl_bad_20261217T102459Z_b98835a` |
| route | `p1_eqy_route_20261217T102000Z_ec248d6` |
| route_bad | `p1_eqy_route_bad_20261217T102050Z_ef40281` |
| state | `p1_eqy_state_20261217T103618Z_178550e` |
| state_bad | `p1_eqy_state_bad_20261217T103617Z_ab05227` |

Runs used local base `5cdca300597c18b83702ece8ef67ae383c2787fc` with
uncommitted scripts. Each receipt records the actual script hashes.
The launcher gained coverage checks and state cases during the work.
The route and sequential proof configurations used for the table are
preserved with the runs. Wall times include setup and exclude container
startup. Concurrent jobs shared the host. Failed and exploratory runs
remain local.
