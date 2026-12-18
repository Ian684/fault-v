# H2T machine core, sequencer and SoC through H2T-4

Reset starts in M-mode with mfvhalt.HALT_ON_TRAP set. Existing firmware
ends with EBREAK and halt_cause 9. Install a word-aligned direct mtvec
handler before `csrci 0x7c0, 1`. Set `csrsi 0x7c0, 1` to restore halt mode.
CLINT starts with MTIP asserted. Program mtimecmp before enabling MTIE.
MSIP and MTIP can wake WFI even when global MIE is clear. Trap entry
sets trap_seen and records trap_cause.

H2T-2 adds RV32M divide (`h2t_div.sv`, 17-cycle unit, D_max 23), U-mode
(mstatus MPP/MPRV/TW, mcounteren, ecall cause 8) and 16-entry PMP
(`h2t_pmp.sv`, pmpcfg0-3, pmpaddr0-15). PMP resets OFF, so M-mode code is
unaffected.

H2T-3 adds the PLIC (`h2t_plic.sv`, 8 sources, base 0x0C00_0000), machine external
interrupts (mcause 0x8000000B), UART RX (0x2000_0108, status bits 2-3) and GPIO change
flags (0x2000_0208, W1C) in an H2T copy of `fault_v_io.sv`, and a `uart_rx` SoC port
(default idle). Nesting is the software convention of spec §5. Spec v0.3.4.

H2T-4 adds idle sequencer context restore and selective EPOCH in `fv2_seq.sv`.
See [spec v0.4.0 §6.2](../../spec/h2t_arch.md) for the register map. Wait for
busy = err = 0, save ring indices, slots, mask and CERT maxima, and preserve
the frames. Reinstall the matching tables and complete the entire restore
before issuing commands. A single ring-state write sets global inited.
The mask persists even through errors. Write zero while idle for full EPOCH.

Run `../venv/Scripts/python.exe -B v2/verify/h2t/core4.py` from the repo root.
Repeat with `--mutant` for the expected interleave failure and MUTANT.txt in
its own receipt. `verify/h2t/regress_h2t4.ps1` adds the normal run to H2T-3.

See [ADR-0032](../../docs/research/ADR/ADR-0032-h2t1-core.md) for timing,
memory checks, the trace format and the H2T-2 decisions. Results and commands:
[H2T-1](../../verify/h2t/RESULTS_H2T1.md), [H2T-2](../../verify/h2t/RESULTS_H2T2.md), [H2T-3](../../verify/h2t/RESULTS_H2T3.md). To create one trace per boot image from the repo root

```powershell
../venv/Scripts/python.exe -B v2/verify/h2t/core.py images.txt
```

Omit images.txt to run the directed images and their scoreboards.
Use [example/images.txt](../../verify/h2t/example/images.txt) for a short
replay with checked-in timer, memory and illegal-instruction traces.

Use `sources("h2t")` in `v2/verify/h2t/run.py`. It starts from the ordered
`v2/verify/soc/run_soc.py::rtl_files()` list and replaces six paths.
Module names are shared. Never compile both versions in one library.

| Omit under v2/rtl | Use under v2/rtl |
|---|---|
| v1_zmmul_p/control_fsm.sv | h2t/control_fsm.sv |
| v1_zmmul_p/fault_v_cpu.sv | h2t/fault_v_cpu.sv |
| v1_zmmul_p/fault_v_io.sv | h2t/fault_v_io.sv |
| state/fv2_seq.sv | h2t/fv2_seq.sv |
| soc/fv2_mmio.sv | h2t/fv2_mmio.sv |
| soc/fv2_soc.sv | h2t/fv2_soc.sv |

Order for the default simulation, relative to `v2/rtl` unless specified

1. `v1_zmmul_p/fault_v_pkg.sv`, `v1_zmmul_p/a_stream_pkg.sv`,
   `h2t/h2t_csr.sv`, `h2t/h2t_clint.sv`, `h2t/h2t_plic.sv`, `h2t/h2t_div.sv`, `h2t/h2t_pmp.sv`, then the remaining sorted
   `v1_zmmul_p/*.sv` except `fault_v_soc.sv`, with the CPU substitutions above.
2. `feed/fv2_dot_engine2.sv`, `state/fv2_ring_chk.sv`, `bounds/fv2_cert_unit.sv`.
3. `h2t/fv2_seq.sv`, `soc/fv2_mem.sv`, `h2t/fv2_mmio.sv`, `h2t/fv2_soc.sv`.
4. Repository `final/design/macros/model.v`, then `v2/verify/soc/tb_soc.sv` and
   the generated top, or `v2/verify/h2t/tb_h2t.sv` for H2T-0 or
   `v2/verify/h2t/tb_core.sv` for H2T-1.

## Sequencer behavior inherited from H2T-0

- **#4** Accept cancel in S_DENSE specifically when FC2 fallback is pending.
  The existing abort path reports valid and cancelled, without logits. FC1
  already released the window. CONV remains non-cancellable.
- **#5** A busy configuration store returns an error and emits no write pulse.
  Software must wait for idle or sticky error before configuring. A rejected
  store can halt the current H2 CPU. The command-store handshake is unchanged.
- **#6** Both failure and EPOCH discard the pending FC2 association. A later
  independent DENSE_BUF cannot publish logits for the failed CERT command.
- **#7** Use 14-bit engine words and the engine's existing 5120-word range
  limit. A descriptor RANGE rejection (including malformed ring geometry
  classified as RANGE) or any active A/B/write port at word 5120 or higher
  sets bus_err and sticky ENGINE/RANGE (4/2). Port faults suppress all SRAM
  enables for that issue, withhold write ready and flush the engine. This
  includes EPOCH fill. Earlier writes are not rolled back. Repair configuration
  and issue EPOCH to recover. Confirm the RANGE classification in H2T-3.
- **§6.2** Read +0x8C0 for done_pending (bit 0) and bus_err (bit 1). Clear
  independently with a word write of ones to +0x410. Reset clears both, set
  wins over clear, and EPOCH does not acknowledge either. Successful commands
  include zero-work RUN, RELEASE and a cancelled RUN after drain (valid
  cancelled result without sequencer error).
- **#8** All 19 fields per layer reset to zero. Writing f0 still validates
  the entry. Omitted fields keep zero after reset, so zero lengths can
  produce the existing LENGTH error.
- **#10** Without SEQ_CERT, writes to +0x408 and +0x40C return the unmapped
  error with no latch or table write. CERT builds retain both ports.

**Halt-mode integration.** A byte store to +0x400 dispatches and then
halts in compatibility mode. Trap mode checks the request in ST_MEM_CHECK
and faults before dispatch. The paired regressions cover specific programs.

**Resolved 2026-12-17 (owner, on the ecosystem's recommendation):** `spec/h2t_arch.md` v0.3.3 §2 keeps these corrections
active in both modes and lists the seven sequencer cases in which H2T differs from H2 in halt mode. No gating on
HALT_ON_TRAP is planned.
