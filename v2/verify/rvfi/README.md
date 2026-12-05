# E20: RVFI + riscv-formal for the Fault-V 2.0 CPU

The core under test is `rtl/v1_zmmul_p` (multi-cycle RV32I + Zmmul control FSM). The frozen RTL is **not edited**.

| File | Role |
|---|---|
| `make_tap_cpu.py` | Generates `fault_v_cpu_tap.sv`: the frozen `fault_v_cpu.sv` with the module renamed and five read-only tap outputs (`a_reg`, `b_reg`, `aluout`, `mem_size`, `instr_class`). It changes no logic. |
| `equiv_check.ys`, `run_equiv.sh` | Yosys `equiv_make/equiv_simple/equiv_induct` between the tap copy (taps deleted) and the frozen CPU. Result 2026-12-06: 5,094 / 5,094 `$equiv` cells proven. |
| `equiv_check_mut.ys`, `run_equiv_mut.sh` | Negative control: the tap copy with `PC+4` changed to `PC+8`. Result: 60 cells unproven, `equiv_status -assert` fails (exit 1), as it should. |
| `rvfi_wrapper.sv` | riscv-formal `rvfi_wrapper`. RVFI is registered one cycle after the core's retire pulse, so `rvfi_pc_wdata` is the PC register written on the retire edge. |

## Supported subset and proof assumptions

- ISA: RV32I + Zmmul (MUL, MULH, MULHSU, MULHU). No DIV/REM, no CSRs, no privilege modes, no interrupts, no FENCE.I, no compressed instructions. FENCE retires as a no-op. The custom-0 dot-product instructions retire through RVFI, but no riscv-formal spec checks them; they are covered by the G2/G3 engine evidence.
- Traps: every trap condition (illegal instruction, ECALL/EBREAK, misaligned access or branch target, bus error, narrow MMIO access) **halts** the core, and the halting instruction never retires. So `rvfi_trap` is always 0, the `ill` and liveness checks do not apply, and a trapping instruction is simply never checked.
- Memory: word-aligned bus with byte strobes (`RISCV_FORMAL_ALIGNED_MEM`).
- Bus ready/valid/error/data are unconstrained solver inputs.
- Solvers: the pinned LibreLane image has only ABC (yosys-abc), no SMT solver, so the checks use `abc bmc3`. z3 in WSL ran out of memory in G2 and is not used.

## How to run (WSL)

```
bash v2/verify/rvfi/run_equiv.sh        # tap copy == frozen CPU (and run_equiv_mut.sh: must fail)
bash v2/verify/rvfi/run_rvfi.sh         # 47 generated checks (cover filtered in checks.cfg now)
bash v2/verify/rvfi/run_mutants.sh      # ALU and PC+8 mutants: must FAIL
bash v2/verify/rvfi/run_reach.sh        # 21 reachability checks: must FAIL (= reachable)
bash v2/verify/rvfi/collect_evidence.sh # copies logs to evidence/g3/rvfi/
```
riscv-formal is cloned at `~/fv2_tools/riscv-formal` (commit c992aa61), downloaded with the user's OK on 2026-12-06.

## Results (2026-12-06), evidence `evidence/g3/rvfi/`

| Check group | Result |
|---|---|
| insn checks for all 37 RV32I instructions (depth 24 cycles) | 37 PASS |
| reg_ch0, pc_fwd, pc_bwd, causal, unique (depth 20-32) | 5 PASS |
| insn MUL, MULH, MULHSU, MULHU | **inconclusive**: abc bmc3 hit the 7,200 s timeout (multiplier equivalence is hard for SAT). Covered instead by the SIM differential (evidence/g4/isa: 1,226 MUL-family retirements, 0 mismatches, mutant detected). |
| cover | not applicable with abc; replaced by `reach/` |
| reach (non-vacuity) | 21/21 instruction classes reachable in frames 7-14, inside the depth-24 window |
| negative controls | ALU mutant: insn_add and insn_addi FAIL. PC+8 mutant: insn_add FAIL; pc_fwd passes because that mutant is self-consistent (expected). |

Engine FAIL results show `DONE (ERROR, rc=16)`: abc found the counterexample, but sby cannot replay it without an SMT solver.

These are **bounded** proofs (BMC from reset), not unbounded ones.
