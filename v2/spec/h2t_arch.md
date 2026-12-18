# H2T architecture specification (v0.5.0 draft, 2026-12-19)

Status: **DRAFT for ecosystem review**. H2T RTL lives in `rtl/h2t/`.
v0.2 answers the ecosystem review of v0.1 (5502da2): halt-on-trap mode (§3.1), U-mode `wfi` (§5), no read side effects
(§6.3), additive sequencer acknowledge (§6.2), interrupt latency bound (§5.1), custom-0 state and Spike masking (§9). See §11.
Every change after this version is reported to fault-v-ecosystem again. H2 (`rtl/v1_zmmul_p`, target `fv2-pynq-k4_75`)
is not changed by anything here.

Reference: RISC-V Unprivileged ISA 20191213 and Privileged Architecture 20211203 (machine and user level). Where this
document and the RISC-V specification disagree, this document is the bug; report it.

## 1. Summary

| Item | H2T |
|---|---|
| ISA string | `rv32im_zicsr` + custom-0 (the 12 Fault-V ops of H2, unchanged encoding and semantics) |
| Compiler | `-march=rv32im_zicsr -mabi=ilp32` (gcc 13.2.0 as in fv2-abi-v1) |
| Privilege modes | M and U. No S-mode, no delegation (medeleg/mideleg absent), no `sret` |
| Harts | 1 (mhartid = 0) |
| Traps | precise; all exceptions of §4; interrupts MSI, MTI, MEI (§5) |
| Timer / software interrupt | CLINT-compatible block at 0x0200_0000 (§6.1) |
| External interrupts | PLIC-compatible block at 0x0C00_0000, 8 sources, one M-mode context (§6.2) |
| Memory protection | PMP, 16 entries, granularity 4 bytes (G = 0) (§7) |
| Divide | DIV, DIVU, REM, REMU (multi-cycle; spec results for /0 and overflow) |
| Not implemented | S-mode, delegation, Sv32/satp, CLIC, hypervisor, F/D/C/A, Zifencei, debug mode/trigger module |
| Reset | pc = 0x0000_0000, privilege M, CSR reset values of §3, halt-on-trap ON (§3.1) |

## 2. Memory map (H2 map unchanged; two new regions)

| Region | Base | Size | Notes |
|---|---|---|---|
| IMEM | 0x0000_0000 | 16 KiB | reset vector at 0x0000_0000 |
| CLINT | 0x0200_0000 | 64 KiB window | new (§6.1) |
| PLIC | 0x0C00_0000 | 4 MiB window | new (§6.2) |
| DMEM | 0x1000_0000 | 16 KiB | as H2 |
| Scratchpad | 0x1001_0000 | 4 KiB | as H2 |
| Program status | 0x2000_0000 | word | as H2 |
| 1.0 DMA job registers | 0x2000_0300 | 32 B | as H2 (`fault_v_dma`, `fault_v_job_regs`) |
| 1.0 accelerator job registers | 0x2000_0400 | 32 B | as H2 (`fault_v_accelerator`, `fault_v_job_regs`) |
| UART TX/status/RX | 0x2000_0100 | 12 B | as H2 (`fault_v_io`) at +0x0/+0x4; H2T adds RX data at +0x8 (§8) |
| GPIO out/in/change | 0x2000_0200 | 12 B | as H2 at +0x0/+0x4; H2T adds the change flags at +0x8 (§6.3) |
| Sequencer MMIO | 0x2000_1000 | 4 KiB | abi_v1 §3 plus IRQ and context registers (§6.2) |
| Stream I/O | 0x2000_2000 | 16 B | as H2 (abi_v1 §4) |

Instructions are fetched from IMEM only, as on H2. A fetch from any other address (DMEM, scratchpad, MMIO, CLINT,
PLIC, unmapped) is an instruction access fault, whatever PMP allows.

**Halt mode is bit-identical to H2, except for the sequencer corrections and additions listed here.** While
HALT_ON_TRAP = 1 (§3.1), every access, including a rejected or narrow MMIO access, behaves exactly as on H2. This includes
H2's side effects: a byte store to sequencer `+0x400` that H2 dispatches and then halts on also dispatches on H2T. The
corrections of Codex review r1 t4 (H2T-0, `rtl/h2t/README.md`) and the additions below are active in both modes, so a
program differs from H2 only if it does one of the following (1-6 are latent H2 defects; no registered model, fv2c output
or FaultOS path does any of 1-9):

1. a configuration store (sequencer offset below `+0x400`) while the sequencer is busy: H2 acknowledges and drops it, H2T
   answers a bus error and writes nothing (t4 #5; with HALT_ON_TRAP = 1 the H2 CPU halts on that error);
2. a store to `+0x408` / `+0x40C` on a build without the certificate unit: H2 acknowledges it, H2T answers the unmapped
   error (t4 #10);
3. a descriptor whose engine access reaches word 5120 or beyond (or a RANGE descriptor error): H2 decodes a non-existent
   bank and acknowledges, H2T sets `bus_err` and the sticky ENGINE/RANGE error (4/2) (t4 #7);
4. a cancel while a CERT command is in its FC2 fallback: H2 loses it, H2T aborts with a cancelled result (t4 #4);
5. a DENSE_BUF completion after a failed CERT command or an EPOCH: H2 may publish stale logits, H2T does not (t4 #6);
6. a run that uses a layer-table field never written since reset: undefined on H2, 0 on H2T (t4 #8);
7. an access to `+0x8C0` (read) / `+0x410` (write) of §6.2: H2 reads zero / rejects the write, H2T implements IRQ flags / acknowledge;
8. an access to any other register H2 does not have (CLINT, PLIC, UART RX `0x2000_0108`, GPIO change flags
   `0x2000_0208`): unmapped error on H2 (a halt), the register on H2T, in both modes.
9. a store to the H2T-4 sequencer context config words (`+0x200..+0x260`, `+0x300..+0x33C`) or a load of the new status
   words (`+0x8C4`, `+0xB00..+0xB3C`) of §6.2: H2 acknowledges the store and ignores it, and the load reads 0 (both inside
   H2's existing windows); H2T applies / returns the context.

Check: the directed tests `verify/h2t/run.py directed` fail on H2 and pass on H2T for 1-6 (one test each), and the H2
regressions C08 and B9 are cycle-identical on H2 and H2T (`verify/h2t/RESULTS.md`). **Precise rejection applies only when HALT_ON_TRAP = 0.** Then any access
outside a mapped region, or one an MMIO block rejects (wrong size, write to a read-only register, read of a write-only
one), is an **access fault** (§4), checked before the bus request, so nothing is dispatched.

CLINT and PLIC accept 32-bit aligned word accesses only. Any other access to them, misaligned included, is a load or
store **access fault** (cause 5/7), never a misaligned exception (cause 4/6). This is the single outcome for those
regions.

## 3. CSRs

Accesses follow the Zicsr rules: an unimplemented CSR, a write to a read-only CSR (address bits [11:10] = 11), or an
access with insufficient privilege (address bits [9:8] above the current mode) raises an illegal-instruction exception.
CSRRS/CSRRC with rs1 = x0 (and the immediate forms with uimm = 0) do not write, so they are legal on read-only CSRs.
WARL fields keep their legal value when written with an illegal one (stated per field).

| CSR | Addr | Access | Reset | Fields / behaviour |
|---|---|---|---|---|
| mvendorid | 0xF11 | MRO | 0 | non-commercial |
| marchid | 0xF12 | MRO | 0 | not registered |
| mimpid | 0xF13 | MRO | 0x0002_0001 | Fault-V 2.0 H2T revision 1 |
| mhartid | 0xF14 | MRO | 0 | |
| mconfigptr | 0xF15 | MRO | 0 | |
| mstatus | 0x300 | MRW | 0x0000_1800 | MIE[3], MPIE[7], MPP[12:11] (WARL: 00 or 11; 01/10 write keeps the old value), MPRV[17], TW[21] (U-mode `wfi` illegal when 1, §5); all other bits read 0 |
| misa | 0x301 | MRW (WARL, writes ignored) | 0x4090_1100 | MXL = 1 (32-bit), I, M, U, X (custom-0 present) |
| mie | 0x304 | MRW | 0 | MSIE[3], MTIE[7], MEIE[11]; other bits 0 |
| mtvec | 0x305 | MRW | 0 | BASE[31:2]; MODE[1:0] read 0 (direct only, writes to MODE ignored) |
| mcounteren | 0x306 | MRW | 0 | CY[0], TM[1], IR[2]; other bits 0 |
| mstatush | 0x310 | MRW | 0 | all bits read 0 (little-endian only) |
| mscratch | 0x340 | MRW | 0 | |
| mepc | 0x341 | MRW | 0 | bits [1:0] read 0 |
| mcause | 0x342 | MRW | 0 | Interrupt[31], code[3:0] (WLRL: written values are kept as written in [31] and [3:0], others 0) |
| mtval | 0x343 | MRW | 0 | see §4 |
| menvcfg | 0x30A | MRW (writes ignored) | 0 | reads 0; no S-mode, so only FIOM could matter and it is fixed at 0 |
| menvcfgh | 0x31A | MRW (writes ignored) | 0 | reads 0 |
| mip | 0x344 | MRW | 0 | MSIP[3], MTIP[7], MEIP[11], all read-only here (set by CLINT/PLIC); writes ignored |
| pmpcfg0..3 | 0x3A0-0x3A3 | MRW | 0 | §7 |
| pmpaddr0..15 | 0x3B0-0x3BF | MRW | 0 | §7 |
| mcycle / mcycleh | 0xB00 / 0xB80 | MRW | 0 | every clock, including wfi stalls |
| minstret / minstreth | 0xB02 / 0xB82 | MRW | 0 | retired instructions (§4.4) |
| mhpmcounter3..31(h) | 0xB03-0xB1F, 0xB83-0xB9F | MRW | 0 | read-only zero (writes ignored) |
| mhpmevent3..31 | 0x323-0x33F | MRW | 0 | read-only zero |
| mcountinhibit | 0x320 | MRW | 0 | read-only zero (counters always run) |
| cycle / cycleh | 0xC00 / 0xC80 | URO | | shadow of mcycle; in U-mode needs mcounteren.CY |
| time / timeh | 0xC01 / 0xC81 | URO | | shadow of CLINT mtime; in M-mode always, in U-mode needs mcounteren.TM |
| instret / instreth | 0xC02 / 0xC82 | URO | | shadow of minstret; in U-mode needs mcounteren.IR |
| hpmcounter3..31(h) | 0xC03-0xC1F, 0xC83-0xC9F | URO | | read zero; in U-mode illegal (mcounteren bits read 0) |
| mfvhalt | 0x7C0 | MRW (custom) | 0x0000_0001 | HALT_ON_TRAP[0]; other bits read 0 (§3.1) |

Writing mcycle or minstret: the written value is visible to the next instruction; the CSR write itself does not
increment minstret's new value (as Spike).

### 3.1 Halt-on-trap mode (mfvhalt.HALT_ON_TRAP, ON at reset)

H2 programs end with `ebreak` (`runtime/fw2/crt0.S`: `call main; ebreak`), and the H2 board runner, testbenches and
receipts detect completion by the resulting halt (manifest `fv2-pynq-k4_75`, `end_of_program`). With mtvec = 0 at reset
a trap would restart the program, so H2T keeps H2's behaviour until software opts in:

- While HALT_ON_TRAP = 1, every exception halts the core exactly as H2 does: no trap entry, **no CSR is written**
  (mepc, mcause, mtval, mstatus, privilege unchanged), the trapping instruction has no side effect (§4.1) and does not
  retire, and the H2 debug outputs are driven as on H2: `halted` = 1, `halt_cause` from the table below (the manifest
  numbering, not mcause), `fault_pc` = pc of the instruction, `fault_addr` as H2 (table below; this is **not** mtval). The core stays
  halted until reset.
- While HALT_ON_TRAP = 1, interrupts are never taken (mip still shows pending sources; `wfi` still wakes on
  `(mip & mie) != 0` and retires, §5).
- Software installs its handler (mtvec), then clears HALT_ON_TRAP with `csrci 0x7C0, 1`; from the next instruction on,
  exceptions and interrupts trap as in §4-§5. Setting it again (`csrsi 0x7C0, 1`) returns to halt behaviour.
- Writes take effect for the next instruction. Only M-mode can access mfvhalt (address bits [9:8] = 11).

| H2T exception (mcause) | halt_cause (manifest) | fault_addr (as H2) |
|---|---|---|
| 2 illegal instruction | 1 illegal | 0 |
| 0 instruction address misaligned | 2 instruction_alignment | jump/branch target (checked when the jump/branch commits; no rd write) |
| 1 instruction access fault (incl. PMP) | 3 fetch_access | fetch pc |
| 4 load address misaligned | 4 load_alignment | load address |
| 6 store address misaligned | 5 store_alignment | store address |
| 5 load access fault (incl. PMP) | 6 load_access | load address |
| 7 store access fault (incl. PMP) | 7 store_access | store address |
| 8 / 11 ecall (U / M) | 8 ecall | 0 |
| 3 breakpoint | 9 ebreak | 0 |
| — | 10 internal: reserved, not raised by H2T | — |

fault_addr follows H2 `rtl/v1_zmmul_p/control_fsm.sv` at f7272017 (`event_addr` defaults to 0 and is set only for
alignment, fetch-access and load/store events). It differs from mtval for illegal (mtval = instruction bits) and
ebreak (mtval = pc).

So an unmodified H2 binary (which never touches mfvhalt) ends with `halted`, `halt_cause` = 9 as on H2, and the
ecosystem runner and receipts work unchanged.

## 4. Exceptions

### 4.1 Causes, mtval and mepc

| mcause | Exception | Raised by | mtval |
|---|---|---|---|
| 0 | Instruction address misaligned | JAL/JALR/taken branch whose target is not 4-byte aligned; reported on the jump/branch | target address |
| 1 | Instruction access fault | fetch from any address outside IMEM (§2), or a PMP denial | fetch address |
| 2 | Illegal instruction | undefined encoding, CSR rules of §3, `mret` in U-mode, `wfi` in U-mode with mstatus.TW = 1 | the instruction bits |
| 3 | Breakpoint | `ebreak` | pc of the ebreak |
| 4 | Load address misaligned | LH/LHU at an odd address, LW not 4-byte aligned (no misaligned support); not for CLINT/PLIC (§2) | load address |
| 5 | Load access fault | unmapped, rejected by an MMIO block (§2), or PMP denial | load address |
| 6 | Store address misaligned | SH/SW misaligned as for loads; not for CLINT/PLIC (§2) | store address |
| 7 | Store access fault | unmapped, rejected by an MMIO block, PMP denial, or a store to IMEM from U-mode not allowed by PMP | store address |
| 8 | Environment call from U-mode | `ecall` in U-mode | 0 |
| 11 | Environment call from M-mode | `ecall` in M-mode | 0 |

With HALT_ON_TRAP = 1 (§3.1) an exception halts instead of trapping; the rest of this section describes the trap
taken when HALT_ON_TRAP = 0. mepc = pc of the trapping instruction for all exceptions. A trapping instruction has no architectural side effect:
no register write, no memory write, no CSR write, no MMIO access issued (stores and MMIO loads are checked before the
bus request).

### 4.2 Priority (highest first, as the privileged spec)

1. Instruction access fault (1)
2. Illegal instruction (2), instruction address misaligned (0), ecall (8/11), ebreak (3) — at most one applies to an
   instruction (misaligned target is only checked for jumps/branches, which are never illegal once decoded)
3. Load/store address misaligned (4/6)
4. Load/store access fault (5/7)

### 4.3 Trap entry and return

Trap entry (exception or interrupt), in one step: mepc, mcause, mtval written; mstatus.MPIE <- MIE, MIE <- 0,
MPP <- current mode; mode <- M; pc <- mtvec.BASE << 2. `mret` (M-mode only): mode <- MPP, MIE <- MPIE, MPIE <- 1,
MPP <- U (00), MPRV <- 0 if the new mode is U; pc <- mepc.

### 4.4 Retirement

minstret counts every instruction that completes without a trap, including custom-0 ops, CSR instructions, `mret`
and `wfi`. Instructions that trap (including `ecall` and `ebreak`) do not retire. A custom-0 or divide operation is
never interrupted part-way: interrupts are taken only between instructions.

## 5. Interrupts

| mcause | Interrupt | Source | Pending bit |
|---|---|---|---|
| 0x8000_0003 | Machine software (MSI) | CLINT msip[0] | mip.MSIP |
| 0x8000_0007 | Machine timer (MTI) | CLINT mtime >= mtimecmp | mip.MTIP |
| 0x8000_000B | Machine external (MEI) | PLIC context 0 had a claimable source at the preceding edge (§6.2) | mip.MEIP |

- Taken when HALT_ON_TRAP = 0, `(mip & mie) != 0` and (mode = U, or mode = M and mstatus.MIE = 1), checked before the next instruction
  starts. Priority when several are pending: MEI > MSI > MTI. mepc = pc of the next instruction not yet executed;
  mtval = 0.
- Interrupts are level-sensitive: software clears the source (CLINT/PLIC) before `mret`.
- `wfi` (privileged spec with no S-mode, as Spike): in U-mode it is an illegal instruction only when mstatus.TW = 1.
  Otherwise (M-mode, or U-mode with TW = 0) it stalls until `(mip & mie) != 0` (regardless of MIE), then retires;
  if the interrupt is enabled for the current mode (U-mode always, M-mode when MIE = 1) it is taken right after,
  with mepc = pc of wfi + 4. mcycle keeps counting during the stall. Spike retires `wfi` without stalling; the
  architectural result (retire, pc + 4) is the same and the stall length is masked in the differential (§9).
- Worst-case latency: §5.1.
- Nested interrupts are a software convention (not hardware preemption): the handler saves mepc, mcause, mstatus,
  raises the PLIC threshold or masks mie bits, sets MIE = 1, and restores before `mret`. A test shows a higher-priority
  PLIC source preempting a lower one this way.

### 5.1 Worst-case interrupt latency

Interrupts are taken only between instructions, and some instructions wait on a device:

- A CPU load/store to DMEM or the scratchpad waits while the sequencer owns memory (`eng_owns`, abi_v1 §1), i.e. for
  the rest of the running sequencer job. The command store to sequencer `+0x400` waits until the sequencer accepts it
  (also up to the rest of a job).
- A store to UART TX (`0x2000_0100`) waits while the transmitter is busy (`fault_v_io`: `req_ready` is low during
  `tx_busy`), i.e. up to one UART frame `U_tx` = 10 bit times. Code that needs bounded latency polls UART status first.
- A load from stream I/O `+0x0` waits while the input FIFO is empty (abi_v1 §4): **unbounded** by the CPU. Code that
  needs bounded latency reads `+0x4` (words available) first and loads `+0x0` only when it is non-zero.
- Divide and custom-0 instructions are never interrupted part-way (§4.4).

Conservative bound in core cycles from a source assertion through the first handler fetch request
(one cycle after the trap edge), assuming continuous eligibility and interrupt enable, no intervening
trap, normal memory response times and no empty stream load:

`L_irq <= max(C_job, U_tx) + D_max + 4`

(`U_tx` = 0 for code that stores to UART TX only after reading TX idle in UART status.)

- `C_job` = cycles of the longest sequencer job that can be running when the interrupt arrives (one CONV/DENSE/CERT
  RUN command, or an INPUT/RELEASE/EPOCH); the sequencer's own count is status word 0x02 (busy cycles), so
  `C_job` is the largest per-command increment of that counter for the loaded model. 0 when the sequencer is idle.
- `D_max` = longest non-interruptible instruction excluding device waits (23 cycles for divide at
  default simulation delays, ADR-0032 H2T-2). Re-evaluate for different memory delays.
- Allow one cycle to present the source at the gateway, one to register MEIP, one to take the
  interrupt at an instruction boundary and one to request the handler fetch. CLINT bypasses the
  PLIC. For a stalled WFI with no device wait, the boundary cycle retires WFI before IRQ entry.
  Counting from a synchronous producer's update edge, the four cycles end at the edge accepting
  the handler fetch if ready. From the first edge sampling live eligibility this takes three cycles.

For a ready instruction port with default response delays and no device waits, the tighter
bound from a synchronous source update to handler fetch is `max(4, D_max + 2)`. The last
fetch that can miss MEIP is one edge after the update. If the preceding instruction retired
on the update edge, the new instruction retires by edge `D_max`, followed by IRQ entry
and handler fetch. A divide starting at this boundary attains 25 cycles. An already stalled
WFI attains the four-cycle case. Both intervals include the handler request edge.

The first handler instruction that touches DMEM (the stack is in DMEM) can again wait up to `C_job`; a handler that
must respond within a few cycles keeps its first instructions register-only (mscratch swap) or runs while the
sequencer is idle. ADR-0032 reports sampled job durations. Device waits and divide need not
occur together, so the sum is not necessarily tight.

## 6. Interrupt controllers

### 6.1 CLINT (base 0x0200_0000; offsets as the SiFive CLINT, which Spike also uses)

| Offset | Register | Reset | Notes |
|---|---|---|---|
| 0x0000 | msip | 0 | bit 0 drives mip.MSIP; other bits read 0 |
| 0x4000 / 0x4004 | mtimecmp low / high | 0 / 0 (MTIP = 1 after reset, §6.2) | MTIP = (mtime >= mtimecmp), unsigned 64-bit compare |
| 0xBFF8 / 0xBFFC | mtime low / high | 0 | increments by 1 every core clock; writable |

64-bit registers are accessed as two words; software updates mtimecmp high-then-low with the usual
`mtimecmp_lo = -1` sequence. mtime counts core clocks (H2T at 75 MHz on PYNQ-Z2 or the ASIC clock); the tick rate is
stated in the target manifest.

### 6.2 PLIC (base 0x0C00_0000; standard PLIC offsets, one context: hart 0 M-mode)

| Offset | Register | Notes |
|---|---|---|
| 0x00_0000 + 4*id | priority[id], id = 1..8 | 3 bits (0..7); 0 = never interrupts; id 0 reserved (reads 0) |
| 0x00_1000 | pending[0] | bits 1..8, read-only |
| 0x00_2000 | enable context 0 | bits 1..8 |
| 0x20_0000 | threshold context 0 | 3 bits; a source interrupts only if priority > threshold |
| 0x20_0004 | claim / complete context 0 | read = claim: highest-priority pending enabled source **with priority > threshold** at acceptance (ties to lowest id), 0 if none. Priority 0 is never claimable. Write id = complete |

MEIP resets low. At each other rising edge it samples whether a claim **would** return a non-zero
id using pre-edge levels and configuration, even without a bus access. Thus a claim can succeed
one cycle before MEIP rises. MEIP can remain high one cycle after the last claim, a threshold
increase, disable or level drop. Handlers must tolerate a claim of 0 and skip completion for it.

Gateways are level-triggered: pending = level AND NOT claimed. Pending follows the level, so a source whose level
falls before it is claimed is no longer pending (a claim then returns another source or 0). Once claimed, the source
stays not-pending until its complete; after complete it is pending again if its level is still high. Sources 3-7 have
no acknowledge register: the level falls when software services the device (writes input, reads output, writes TX,
pops RX, clears the GPIO change flags). Sources:

| id | Source | Level is high while |
|---|---|---|
| 1 | Sequencer done | sequencer `done_pending` = 1 (sequencer IRQ flags, below) |
| 2 | Sequencer error | sequencer status error bit set |
| 3 | Stream input available | the stream input FIFO holds at least one word (`+0x4` words available > 0), so a load from `+0x0` does not wait |
| 4 | Stream output ready | always 1: the output port (`+0x8`) has no back-pressure in abi_v1 §4, so a store never waits |
| 5 | UART TX idle | UART not busy |
| 6 | UART RX data | a received byte is waiting (H2T adds a readable RX data/status pair, §8) |
| 7 | GPIO input change | GPIO change flags (§6.3) non-zero |
| 8 | Bus error | sequencer `bus_err` = 1 (sequencer IRQ flags, below); cleared by the 0x410 acknowledge |

Sequencer additions preserve every abi_v1 §3 offset, field and meaning. H2 rejects the IRQ acknowledge write
with an access error and reads zero for IRQ flags.

| Offset | Dir | Register | Notes |
|---|---|---|---|
| 0x8C0 (status word 0x30) | R | sequencer IRQ flags | [0] done_pending: set when any accepted command (EPOCH, INPUT, RUN, RELEASE) completes without error, including commands that never raise busy (RELEASE, a RUN with no work); [1] bus_err: set when an engine-side memory access falls outside the physical map (for example engine word >= 5120, beyond the scratchpad) and is rejected instead of acknowledged (exact condition in the H2T-3 ADR); other bits 0. Reading has no side effect |
| 0x410 | W | sequencer IRQ acknowledge | write 1 to clear: bit 0 clears done_pending, bit 1 clears bus_err; 0 bits leave a flag unchanged. A flag set in the same cycle as its clear stays set |

Source 2 (error) stays the abi_v1 sticky error bit, cleared only by EPOCH as on H2.

#### Sequencer context (H2T-4)

Use aligned 32-bit words. Both offset columns give bytes from `0x2000_1000`. Parentheses give
the corresponding config or status word index. The SoC uses NR = 5, W = 16 and XS = 64.
Use 0 ≤ r < NR and 0 ≤ i < XS/4. Unused high bits read zero and are ignored on write.

| Field | Config write | Status read | Bits |
|---|---|---|---|
| hi[r] | +0x200 + 4r (0x80+r) | +0x840 + 4r (0x10+r, existing) | [W-1:0] last produced index |
| slot_hi[r] | +0x220 + 4r (0x88+r) | +0x860 + 4r (0x18+r, existing) | [W-2:0] physical slot of hi |
| rd_lo[r] | +0x240 + 4r (0x90+r) | +0x880 + 4r (0x20+r, existing) | [W-1:0] first unreleased index |
| EPOCH mask | +0x260 (0x98) | +0x8C4 (0x31) | [NR-1:0] bit r selects ring r |
| CERT maxima | +0x300 + 4i (0xC0+i) | +0xB00 + 4i (0xC0+i) | byte b holds xmax_mem[4i+b], b = 0..3, byte 0 in bits [7:0] |

H2 `rtl/soc/fv2_mmio.sv` accepts config stores below +0x400 and status loads at +0x800..+0xBFC.
H2 `rtl/state/fv2_seq.sv` decodes config words below 0x80 only. All the table's writes are
acknowledged no-ops there. The three existing status ranges retain their values on H2. The mask
and maxima reads return the default zero. Reverse directions fault. The certificate table ports
at +0x408/+0x40C are separate.

Only S_IDLE applies context writes. Busy stores follow §2 item 1, with no update and a bus error
in halt mode or a store access fault before dispatch in trap mode. S_ERR acknowledges and ignores
context stores, even though ordinary geometry and layer writes still work for recovery.
Ring and mask status remain readable throughout. Maxima reset to zero and read zero outside S_IDLE.
Without SEQ_CERT the maxima window reads zero and ignores writes subject to the same busy rule.

Any valid ring-state write sets global `inited`, including before the first EPOCH. Writing only
maxima or the mask leaves it unchanged. Restore writes neither issue commands nor signal completion.
The mask persists until rewritten or reset. Zero (reset) selects all rings. EPOCH zero-fills only
selected rings and resets their hi to -1, rd_lo to 0 and slot_hi to cap-1 (0 for zero capacity).
Unselected rings retain frames and state. Keep physical regions disjoint. EPOCH clears all maxima
only if the current CERT input ring (x_ring from the last CERT layer definition) is selected.
Set up this layer before EPOCH. Error clearing, epoch_id increment, inited and done_pending keep
their existing EPOCH semantics, including on recovery with the saved mask.

**Invariant I after restore holds only if software restores exactly the values saved under the same
ring configuration and the same frame contents. Hardware does not check it.** Switch at a completed
job with busy = err = 0 and serialize access through the last restore store. Save ring state, mask
and all CERT maxima. Keep disjoint frames resident or copy them out and back while idle. Reinstall
the model's shadow configuration, including layer and certificate tables, and restore its state
before issuing any command. Inaccurate maxima can invalidate certification. Counters, errors, result
status and IRQ flags are global. Consume results and service pending events before switching.

Pending is live from the first cycle after reset. A source whose level is already high, such as source 5 (UART TX
idle), is pending at once. Every enable and priority is 0 at reset, so it cannot interrupt until software enables it.
Software that enables a source should expect an immediate claim if its level is high.

Reset values of all H2T device state are 0: done_pending, bus_err, the GPIO change flags, every PLIC priority,
enable, threshold, pending and claimed bit, CLINT msip, mtime and mtimecmp (so MTIP reads 1 after reset until software
writes mtimecmp; mie = 0 keeps it from being taken), and the UART RX valid flag. No state survives a reset. Sources 3-4
were fixed in v0.3.4 (H2T-3 ADR, ADR-0032).

### 6.3 No read side effects

Reading any H2T register leaves all state unchanged, so a debugger, RVFI monitor or simulator read cannot change
behaviour. Flags that interrupts depend on are cleared by an explicit write-1-to-clear:

| Address | Dir | Register | Notes |
|---|---|---|---|
| 0x2000_0208 | R | GPIO change flags | [0] gpio_in[0] changed, [1] gpio_in[1] changed, set when the synchronized input differs from its value one cycle earlier; other bits 0 |
| 0x2000_0208 | W | GPIO change clear | write 1 to clear each bit; a change in the same cycle keeps the bit set. No change is flagged in the first 3 cycles after reset (the input synchronizer is filling), so a pin already high at reset is not a change |
| 0x2000_1410 / 0x2000_18C0 | W / R | sequencer IRQ acknowledge / flags | §6.2 |

The only reads that change state are two that the standards or H2 already define, and debuggers must not issue them:
the PLIC claim read (`0x0C20_0004`, PLIC specification) and the stream input pop (`0x2000_2000`, abi_v1 §4, as on H2).
UART RX data (`0x2000_0108`) does not pop on read; software pops it by writing any value to `0x2000_0108`
(H2T-3 ADR).

## 7. PMP

- 16 entries, pmpcfg0..3 hold 8-bit cfg fields: R[0], W[1], X[2], A[4:3] (OFF, TOR, NA4, NAPOT), L[7]; bits [6:5] read 0.
- Granularity G = 0 (4 bytes): NA4 and NAPOT down to 8 bytes are both available. pmpaddr holds address[33:2]
  (bits above 31 of the physical address are 0 on H2T).
- Matching: the lowest-numbered entry that matches **any** byte of the access is selected. The access fails unless
  that entry matches all of its bytes (privileged spec §3.7.1; lower entries are never skipped). U-mode: an access with no matching entry fails. M-mode: allowed unless the matching entry
  has L = 1 and lacks the permission. With mstatus.MPRV = 1 and MPP = U, M-mode loads/stores are checked as U-mode.
- A cfg write with R = 0 and W = 1 (reserved) stores W = 0; the other fields are written as given (as Spike). No other
  combination is altered.
- Locked entries (L = 1) ignore writes to their cfg and pmpaddr, and the pmpaddr of the entry below a locked TOR entry
  is also write-protected; only reset clears L.
- Denials raise instruction/load/store access faults (§4) with mtval = address.
- Bus masters other than the CPU (sequencer, stream engine, DMA of the 1.0 accelerator) are not checked by PMP.
  Isolation of U-mode code from them is done by denying U-mode access to their MMIO pages.

## 8. Other changes against H2

- H2T-4 adds software-managed sequencer context switching (§6.2). CPU DMEM and scratchpad accesses
  still wait during jobs. Only trusted software should have write access to sequencer MMIO (§7).

- Halts: while HALT_ON_TRAP = 1 (reset) exceptions halt exactly as on H2 (§3.1). After software clears it,
  exceptions trap, and the H2 debug outputs (`halt_cause`, `fault_pc`, `fault_addr`) mirror the last trap (halt_cause
  numbering of §3.1, mepc, mtval) with `halted` = 0 and a `trap_seen` bit, so the H2C logic-analyzer mapping keeps
  working. A 32-bit `trap_cause` output carries mcause of the last trap (bit 31 set for interrupts). For an interrupt
  `halt_cause` = 0 and `fault_addr` = 0, so a debugger tells interrupts from exceptions by `trap_cause[31]`.
- The program-status word (0x2000_0000) keeps its H2 meaning for testbenches and the board runner.
- UART: H2T adds RX data (0x2000_0108: read = byte, no side effect; write = pop) and RX valid in UART status bit 2,
  backed by the existing `fault_v_uart_rx` and a one-byte holding register. A read with RX valid = 0 returns 0. A byte
  that arrives while the register is full is dropped (the held byte is kept) and sets RX overrun, UART status bit 3;
  the pop clears it; a byte that arrives in the same cycle as the pop is held. A frame error delivers no byte (as
  `fault_v_uart_rx`) and sets nothing. On the ASIC the RX pin is the boot loader's `uart_rx`, shared after boot.
- Custom-0 ops are legal in U-mode. They have **no hidden architectural state**: each reads its source registers and
  writes rd only, so a context switch saves x1-x31 and the CSRs and nothing else.
- `fence` is a no-op as in H2; `fence.i` is illegal (Zifencei not implemented; IMEM is written only by the loader).

## 9. Verification hooks (for H2T-1..3)

- riscv-formal with the CSR and trap checks enabled for this CSR set; RVFI extended with trap and interrupt fields.
- riscv-arch-test: rv32i, M, privileged M/U, PMP; Spike with `--isa=rv32im_zicsr_zicntr --priv=mu` (Spike 5d6a5a45
  needs zicntr for cycle/time/instret), sha256 of the Spike binary in every receipt. Spike's own CLINT, PLIC and boot ROM
  occupy the H2T map, so Spike runs place the program at 0x8000_0000 (relocated test image); CLINT/PLIC are not
  compared. Arch tests install a handler and clear HALT_ON_TRAP first.
- Spike differential scope. Compared: pc, instruction, rd writes, memory writes, CSR writes, trap cause/epc/tval.
  **Masked**: mcycle/cycle(h), time/timeh and CLINT mtime (Spike's mtime is instruction-driven), mip, and the timing of
  interrupts and `wfi` stalls (Spike has no Fault-V interrupt sources). mfvhalt is not in Spike: the harness registers
  it through Spike's extension interface (bit 0 only, no other effect; extension sha256 in the receipt), and a halt
  under HALT_ON_TRAP = 1 ends the comparison at that instruction. PLIC, CLINT and interrupt behaviour is verified by
  RVFI trap/interrupt checks and directed tests, not by Spike.
- Known Spike deviations, masked or expected in every Spike comparison (found by the ecosystem differential,
  receipt k2-h2t-spike-20261212T060536Z-be8e11c1, Spike 5d6a5a45):
  - `fence.i`: Spike executes it even without Zifencei in `--isa`; H2T raises illegal instruction. Tests that contain
    it expect the divergence.
  - WARL/WLRL choices: an mstatus.MPP write of 01/10 becomes U on Spike (H2T keeps the old value, §3); Spike's
    mcounteren has writable bits beyond CY/TM/IR; Spike's mcause keeps bits outside [31] and [3:0]. These CSR fields
    are compared under the H2T mask only.
  - Spike logs `tcontrol` on `mret` (its trigger module; H2T has none): ignored.
- RTL retirement trace (H2T-1 deliverable, for the ecosystem model as reference): the H2T RTL testbench writes one
  record per retired or trapping instruction, RVFI-like: order, pc, insn, priv, rd/value, mem addr/rmask/wmask/rdata/
  wdata, trap (cause, epc, tval), interrupt flag with its cause, every CSR written by the instruction (address and
  new value, including trap-entry writes of mepc/mcause/mtval/mstatus), mfvhalt state. The format is fixed in the
  H2T-1 ADR and reported.
- Directed tests agreed with the ecosystem model (v0.3.1): a `wfi` stalled until an interrupt retires first, so the
  trap has mepc = wfi + 4; mcycle, minstret and mtime wrap at 64 bits (low-word carry into the high word, and
  all-ones + 1 = 0); a CSR write to mcycle/minstret is the value the next instruction reads (no increment for the
  writing instruction); MTIP = 1 right after reset with mtimecmp = 0.
- H2 regressions (1.0 and 2.0 suites) re-run on H2T unchanged: with HALT_ON_TRAP = 1 at reset, every H2 program
  (including its final `ebreak`) must behave exactly as on H2, debug outputs included.

## 10. Open points to settle in the H2T-1 ADR (reported if they change anything above)

- Whether instruction access faults on MMIO fetches are detected at decode of the address (planned) or on the bus
  response.
- PLIC source list (§6.2) against the final sequencer/stream status bits. **Settled in v0.3.4** (sources 3-4).
- PYNQ-Z2 clock for the H2T FPGA build (75 MHz target; lower if it does not fit or close timing).
- `D_max` (divider latency) and measured `C_job` per registered model (§5.1); the sequencer `bus_err` condition and
  UART RX pop register (§6.2, §6.3).

## 11. Changes from v0.1 (ecosystem review of 5502da2)

v0.5.0 (H2T-5, 2026-12-19) registers MEIP (§6.2) and budgets one extra cycle (§5.1).
Live claims, CLINT, interrupt priority and halt-mode execution timing are unchanged.

v0.4.0 (H2T-4, 2026-12-18) adds idle ring restore, packed CERT maxima and persistent masked EPOCH
for INT04 (§§2, 6.2, 8). It specifies software's restore obligations and corrects the H2 read
description for +0x8C0.

v0.3.4 (H2T-3 RTL, 2026-12-18): §6.2 sources 3-4 defined from the CPU's side (stream input available; stream output
ready, always 1) instead of the sensor's side, which no CPU handler can act on; §2 item 8 lists the new H2T
registers as a halt-mode difference (H2 answers them with the unmapped error); §6.3 GPIO change flags ignore the
first 3 cycles after reset; §8 RX pop and arrival in the same cycle hold the new byte. Reported to fault-v-ecosystem.

| # | Review item | v0.2 |
|---|---|---|
| Blocker | `ebreak` ends H2 programs; v0.1 trapped to mtvec = 0 and restarted | mfvhalt (0x7C0) HALT_ON_TRAP, 1 at reset: exceptions halt exactly as H2 with the manifest halt_cause numbering, no CSR writes, interrupts not taken (§3.1, §4.1, §5, §8, §9) |
| 1 | U-mode `wfi` | illegal only when mstatus.TW = 1, otherwise as M-mode (privileged spec without S-mode, Spike) (§3, §4.1, §5) |
| 2 | Read side effects of PLIC sources 7 and 8 | write-1-to-clear GPIO change flags and sequencer IRQ acknowledge; general no-read-side-effect rule with the two inherited exceptions named (§6.2, §6.3) |
| 3 | Source 1 acknowledge | additive sequencer registers at new offsets 0x410 / 0x8C0; abi_v1 unchanged (§6.2) |
| 4 | Interrupt latency | `L_irq <= C_job + D_max + 3`, plus the unbounded stream-pop case found while answering (§5.1) |
| 5 | Custom-0 state, Spike masking | no hidden state (§8); differential compares/masks list (§9) |

v0.3.3 (H2T-0 RTL, owner decision 2026-12-17 on the ecosystem's recommendation): §2 halt mode is bit-identical to H2
except for the seven listed sequencer cases; the t4 corrections stay active in both modes instead of being gated on
HALT_ON_TRAP. Test 7 (new offsets) is covered by the §6.2 flag tests of H2T-1.

v0.3.2 (ecosystem questions on f8e4b24): §6.2 states that pending is live from reset (a source that is already high,
such as UART TX idle, is pending at once); §8 defines an empty RX read (0) and RX overrun (drop the new byte, status
bit 3, cleared by pop). The stream sources 3-4 and the exact bus_err condition stay H2T-3 ADR items; models drive them
from an external hook until then.

v0.3.1: §6.1 mtimecmp reset value corrected to 0, matching §6.2 (it still said all-ones; found by the ecosystem
model alignment); §9 adds the wfi, 64-bit wrap, counter-write and MTIP-at-reset directed tests.

v0.3 (Codex review r1 of 5fc4ffa, `docs/reviews/CODEX_R1_TRIAGE.md` t1; ecosystem comments). §2 adds the 1.0 DMA and
accelerator job-register windows, fetch from IMEM only, halt mode bit-identical to H2 (precise MMIO rejection only
with HALT_ON_TRAP = 0), and a single access-fault outcome for CLINT/PLIC. §3 adds menvcfg/menvcfgh (read 0). §5.1
adds UART TX blocking (`U_tx`). §6.2 defines the gateway (pending follows level), done_pending on every completed
command, bus_err's condition and acknowledge, and reset values of all new state. §7 PMP first match by any byte.
§8 adds the `trap_cause` output. PLIC claim keeps the threshold (pinned Spike `plic.cc` `context_best_pending()`, PLIC
spec 1.0.0 §6). Halt-on-trap at reset stays as agreed; cost: firmware that never clears mfvhalt takes no interrupts.

v0.2.3: §9 retirement trace adds the interrupt cause and every CSR write (address, new value). No architectural change.

v0.2.2 (ecosystem Spike differential): §9 Spike ISA string with zicntr, program at 0x8000_0000, known Spike
deviations (fence.i, WARL/WLRL, tcontrol), RTL retirement trace as an H2T-1 deliverable. No architectural change.

v0.2.1 (ecosystem follow-up on d17a9e7): halt-mode fault_addr is H2's, not mtval (§3.1 table); PLIC claim applies the
threshold (§6.2); PMP cfg R = 0, W = 1 stores W = 0 (§7).
