# H2 SRAM 1rw1r port conflict (PRESILICON P1, 2026-12-17)

The macro `sky130_sram_2kbyte_1rw1r_32x512_8` has port 0 (read/write) and port 1 (read only), both on `clk`. A port-0 write
and a port-1 read of the same address in the same cycle gives undefined read data. The question is whether H2 can reach
that case. Method: reading the RTL and relying on existing formal results. No new SoC-level formal property was run.

## Who drives the ports (`rtl/soc/fv2_mem.sv`)
- Port 1 is used only by DMEM/scratch banks, for the engine's B read: `csb1 = !(eng_owns && rb_en && bank)`. IMEM ties it off.
- Port 0 serves, in priority order, the engine A read, the engine W write (only if A does not use that bank in that cycle),
  the boot loader and the CPU. The boot loader and the CPU are accepted only when `!eng_owns`, i.e. while the sequencer is idle.
- Engine W comes from `fv2_seq`: `w_valid` is the sequencer's own zero-fill in `S_FILL`, otherwise the engine's write-back.

## Why the conflict cannot happen
1. **CPU/loader vs engine:** they are excluded by `eng_owns` (`req_ready` and `boot_ready` are low while the sequencer is busy).
2. **Sequencer zero-fill vs B read:** `S_FILL` is a sequencer state in which no engine job is running. Jobs are started only
   from `S_START`/`S_WAIT`, so `rb_en` is 0 during the fill.
3. **Write-back vs B read in the same job:** the engine rejects any descriptor whose dst footprint intersects the A, B (ring
   footprint in ring mode) or bias-table footprint (`OVERLAP`, cause 3), with no memory access. This is formal property P6 of G2
   (E16, ADR-0017), and mutant f7 is killed.
4. **Write-back of one job vs B read of the next:** `accept` needs `!busy`, and `busy` covers every pipeline stage, the write
   queue (`q_count`) and in-flight requests. A new job starts only after the previous one has written everything.

Therefore a same-address port-0 write and port-1 read is unreachable in H2. Same-bank port-0 sharing between A and W is
resolved by the mux priority (W waits), not by the macro.

## Limits
- This is an argument over the RTL plus G2's engine-level proof. No single SoC-level assertion (`!(w && rb && same address)`)
  has been model-checked. That property is the natural addition when the H2T SoC formal harness exists (H2T-1..3).
- The OpenRAM model's behaviour under a conflict was not characterised (P2: no SPICE run on this host).
