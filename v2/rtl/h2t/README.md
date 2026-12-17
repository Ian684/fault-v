# H2T-0 sequencer and SoC

Use `sources("h2t")` in `v2/verify/h2t/run.py`. It starts from the ordered
`v2/verify/soc/run_soc.py::rtl_files()` list and replaces exactly three paths.
Module names are shared. Never compile both versions in one library.

| Omit under v2/rtl | Use under v2/rtl |
|---|---|
| state/fv2_seq.sv | h2t/fv2_seq.sv |
| soc/fv2_mmio.sv | h2t/fv2_mmio.sv |
| soc/fv2_soc.sv | h2t/fv2_soc.sv |

Order for the default simulation, relative to `v2/rtl` unless specified

1. `v1_zmmul_p/fault_v_pkg.sv`, `v1_zmmul_p/a_stream_pkg.sv`, then the remaining
   sorted `v1_zmmul_p/*.sv` except `fault_v_soc.sv`.
2. `feed/fv2_dot_engine2.sv`, `state/fv2_ring_chk.sv`, `bounds/fv2_cert_unit.sv`.
3. `h2t/fv2_seq.sv`, `soc/fv2_mem.sv`, `h2t/fv2_mmio.sv`, `h2t/fv2_soc.sv`.
4. Repository `final/design/macros/model.v`, then `v2/verify/soc/tb_soc.sv` and
   the generated top, or `v2/verify/h2t/tb_h2t.sv` for the directed suite.

## Open for the H2T-1 ADR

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
  cancelled result without sequencer error). No PLIC or CPU CSR changes here.
- **#8** All 19 fields per layer reset to zero. Writing f0 still validates
  the entry. Omitted fields keep zero after reset, so zero lengths can
  produce the existing LENGTH error.
- **#10** Without SEQ_CERT, writes to +0x408 and +0x40C return the unmapped
  error with no latch or table write. CERT builds retain both ports.

**Halt-mode integration.** This tree still uses the H2 CPU. It preserves the
inherited narrow-store dispatch, including a byte store to +0x400 followed
by an error (§2, t4 #3). There is no HALT_ON_TRAP signal yet. The six
requested corrections and §6.2 offsets are active unconditionally. Literal
H2 identity for *every* access conflicts with changing the responses to
busy configuration and non-CERT stores in the same mode. Resolve the scope
of §2 for these cases before CSR integration. The paired regressions cover
the listed programs, not universal equivalence.

**Resolved 2026-12-17 (owner, on the ecosystem's recommendation):** `spec/h2t_arch.md` v0.3.3 §2 keeps these corrections
active in both modes and lists the seven sequencer cases in which H2T differs from H2 in halt mode. No gating on
HALT_ON_TRAP is planned.
