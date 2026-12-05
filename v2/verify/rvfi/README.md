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

## Status

- Wrapper written, tap equivalence proven (with negative control).
- **Blocked:** the riscv-formal framework (github.com/YosysHQ/riscv-formal) is not on this machine. Downloading it needs the user's OK.
