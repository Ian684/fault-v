# H2T architecture specification (v0.1 draft, 2026-12-11)

Status: **DRAFT for ecosystem review** (P4b stage 0 of `docs/presilicon/PRESILICON_PLAN.md`). No H2T RTL exists yet.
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
| Reset | pc = 0x0000_0000, privilege M, CSR reset values of §3 |

## 2. Memory map (H2 map unchanged; two new regions)

| Region | Base | Size | Notes |
|---|---|---|---|
| IMEM | 0x0000_0000 | 16 KiB | reset vector at 0x0000_0000 |
| CLINT | 0x0200_0000 | 64 KiB window | new (§6.1) |
| PLIC | 0x0C00_0000 | 4 MiB window | new (§6.2) |
| DMEM | 0x1000_0000 | 16 KiB | as H2 |
| Scratchpad | 0x1001_0000 | 4 KiB | as H2 |
| Program status | 0x2000_0000 | word | as H2 |
| UART TX/status | 0x2000_0100 | 8 B | as H2 (`fault_v_io`) |
| GPIO out/in | 0x2000_0200 | 8 B | as H2 |
| Sequencer MMIO | 0x2000_1000 | 4 KiB | as H2 (abi_v1 §3) |
| Stream I/O | 0x2000_2000 | 16 B | as H2 (abi_v1 §4) |

Any access outside a mapped region, or one an MMIO block rejects (wrong size, write to a read-only register, read of
a write-only one), is an **access fault** (§4), not a halt as in H2. CLINT and PLIC accept 32-bit aligned word
accesses only; anything else is an access fault.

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
| mstatus | 0x300 | MRW | 0x0000_1800 | MIE[3], MPIE[7], MPP[12:11] (WARL: 00 or 11; 01/10 write keeps the old value), MPRV[17], TW[21]; all other bits read 0 |
| misa | 0x301 | MRW (WARL, writes ignored) | 0x4090_1100 | MXL = 1 (32-bit), I, M, U, X (custom-0 present) |
| mie | 0x304 | MRW | 0 | MSIE[3], MTIE[7], MEIE[11]; other bits 0 |
| mtvec | 0x305 | MRW | 0 | BASE[31:2]; MODE[1:0] read 0 (direct only, writes to MODE ignored) |
| mcounteren | 0x306 | MRW | 0 | CY[0], TM[1], IR[2]; other bits 0 |
| mstatush | 0x310 | MRW | 0 | all bits read 0 (little-endian only) |
| mscratch | 0x340 | MRW | 0 | |
| mepc | 0x341 | MRW | 0 | bits [1:0] read 0 |
| mcause | 0x342 | MRW | 0 | Interrupt[31], code[3:0] (WLRL: written values are kept as written in [31] and [3:0], others 0) |
| mtval | 0x343 | MRW | 0 | see §4 |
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

Writing mcycle or minstret: the written value is visible to the next instruction; the CSR write itself does not
increment minstret's new value (as Spike).

## 4. Exceptions

### 4.1 Causes, mtval and mepc

| mcause | Exception | Raised by | mtval |
|---|---|---|---|
| 0 | Instruction address misaligned | JAL/JALR/taken branch whose target is not 4-byte aligned; reported on the jump/branch | target address |
| 1 | Instruction access fault | fetch from an unmapped address, a non-executable region (MMIO, CLINT, PLIC), or a PMP denial | fetch address |
| 2 | Illegal instruction | undefined encoding, CSR rules of §3, `mret` in U-mode, `wfi` in U-mode, `wfi` with TW = 1 in U-mode | the instruction bits |
| 3 | Breakpoint | `ebreak` | pc of the ebreak |
| 4 | Load address misaligned | LH/LHU at an odd address, LW not 4-byte aligned (no misaligned support) | load address |
| 5 | Load access fault | unmapped, rejected by an MMIO block (§2), or PMP denial | load address |
| 6 | Store address misaligned | SH/SW misaligned as for loads | store address |
| 7 | Store access fault | unmapped, rejected by an MMIO block, PMP denial, or a store to IMEM from U-mode not allowed by PMP | store address |
| 8 | Environment call from U-mode | `ecall` in U-mode | 0 |
| 11 | Environment call from M-mode | `ecall` in M-mode | 0 |

mepc = pc of the trapping instruction for all exceptions. A trapping instruction has no architectural side effect:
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
| 0x8000_000B | Machine external (MEI) | PLIC context 0 has a claimable source above threshold | mip.MEIP |

- Taken when `(mip & mie) != 0` and (mode = U, or mode = M and mstatus.MIE = 1), checked before the next instruction
  starts. Priority when several are pending: MEI > MSI > MTI. mepc = pc of the next instruction not yet executed;
  mtval = 0.
- Interrupts are level-sensitive: software clears the source (CLINT/PLIC) before `mret`.
- `wfi`: in M-mode, stalls until `(mip & mie) != 0` (regardless of MIE), then retires; if MIE = 1 the interrupt is
  taken right after, with mepc = pc of wfi + 4. In U-mode, `wfi` is an illegal instruction (TW has no further effect
  here; kept as a readable bit for compatibility). mcycle keeps counting during the stall.
- Nested interrupts are a software convention (not hardware preemption): the handler saves mepc, mcause, mstatus,
  raises the PLIC threshold or masks mie bits, sets MIE = 1, and restores before `mret`. A test shows a higher-priority
  PLIC source preempting a lower one this way.

## 6. Interrupt controllers

### 6.1 CLINT (base 0x0200_0000; offsets as the SiFive CLINT, which Spike also uses)

| Offset | Register | Reset | Notes |
|---|---|---|---|
| 0x0000 | msip | 0 | bit 0 drives mip.MSIP; other bits read 0 |
| 0x4000 / 0x4004 | mtimecmp low / high | 0xFFFF_FFFF / 0xFFFF_FFFF | MTIP = (mtime >= mtimecmp), unsigned 64-bit compare |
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
| 0x20_0004 | claim / complete context 0 | read = claim (highest priority pending enabled source, ties to the lowest id; 0 if none); write id = complete |

Gateways are level-triggered: a source is pending while its level is high and it is not claimed; after complete it may
become pending again. Sources:

| id | Source | Level is high while |
|---|---|---|
| 1 | Sequencer done | sequencer idle with a completed command not yet acknowledged (abi_v1 §3 status) |
| 2 | Sequencer error | sequencer status error bit set |
| 3 | Stream input FIFO below its low-water mark | stream I/O can accept input |
| 4 | Stream output available | stream I/O has output to read |
| 5 | UART TX idle | UART not busy |
| 6 | UART RX data | a received byte is waiting (H2T adds a readable RX data/status pair, §8) |
| 7 | GPIO input change | either GPIO input differs from its value at the last read of GPIO_IN |
| 8 | Bus error | a device-side (sequencer/stream engine) bus error was latched; cleared by reading its status |

Exact register names for sources 1-4 and 8 are fixed in the H2T-3 ADR against abi_v1; any change is reported.

## 7. PMP

- 16 entries, pmpcfg0..3 hold 8-bit cfg fields: R[0], W[1], X[2], A[4:3] (OFF, TOR, NA4, NAPOT), L[7]; bits [6:5] read 0.
- Granularity G = 0 (4 bytes): NA4 and NAPOT down to 8 bytes are both available. pmpaddr holds address[33:2]
  (bits above 31 of the physical address are 0 on H2T).
- Matching is by the lowest-numbered entry that matches all bytes of the access; an access that matches only some
  bytes of an entry fails. U-mode: an access with no matching entry fails. M-mode: allowed unless the matching entry
  has L = 1 and lacks the permission. With mstatus.MPRV = 1 and MPP = U, M-mode loads/stores are checked as U-mode.
- Locked entries (L = 1) ignore writes to their cfg and pmpaddr, and the pmpaddr of the entry below a locked TOR entry
  is also write-protected; only reset clears L.
- Denials raise instruction/load/store access faults (§4) with mtval = address.
- Bus masters other than the CPU (sequencer, stream engine, DMA of the 1.0 accelerator) are not checked by PMP.
  Isolation of U-mode code from them is done by denying U-mode access to their MMIO pages.

## 8. Other changes against H2

- Halts are replaced by traps. The H2 debug outputs (`halt_cause`, `fault_pc`, `fault_addr`) become a mirror of the
  last trap (mcause code, mepc, mtval) plus a `trap_seen` bit, so the H2C logic-analyzer mapping keeps working.
- The program-status word (0x2000_0000) keeps its H2 meaning for testbenches and the board runner.
- UART: H2T adds RX data (0x2000_0108, read) and RX valid in UART status bit 2, backed by the existing `fault_v_uart_rx`.
- Custom-0 ops are legal in U-mode (they only read and write integer registers).
- `fence` is a no-op as in H2; `fence.i` is illegal (Zifencei not implemented; IMEM is written only by the loader).

## 9. Verification hooks (for H2T-1..3)

- riscv-formal with the CSR and trap checks enabled for this CSR set; RVFI extended with trap and interrupt fields.
- riscv-arch-test: rv32i, M, privileged M/U, PMP; Spike with `--isa=rv32im_zicsr --priv=mu` and the memory map of §2
  (CLINT/PLIC at Spike's default bases), sha256 of the Spike binary in every receipt.
- H2 regressions (1.0 and 2.0 suites) re-run on H2T: programs that never trap must behave exactly as on H2.

## 10. Open points to settle in the H2T-1 ADR (reported if they change anything above)

- Whether instruction access faults on MMIO fetches are detected at decode of the address (planned) or on the bus
  response.
- PLIC source list (§6.2) against the final sequencer/stream status bits.
- PYNQ-Z2 clock for the H2T FPGA build (75 MHz target; lower if it does not fit or close timing).
