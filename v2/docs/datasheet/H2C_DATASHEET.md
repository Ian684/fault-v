# Fault-V H2C · preliminary datasheet

**Pre-silicon tape-out candidate. No silicon has been fabricated.** H2C pairs the H2T core with the Caravel `user_project_wrapper`. The interface is **DRAFT**. The only global-route pass below predates the Wishbone bridge. See [H2C limitations](LIMITS.md#h2c) before planning bring-up.

### Reading the evidence

Each class and source covers its paragraph and following table unless a row supplies its own. Paths start at the repository root. Run IDs expand to `v2/evidence/runs/<id>/`. Names, revisions, section numbers and run IDs identify records. **THEORETICAL** describes the design, **SIM** simulation, **SYNTH** the synthesized netlist and **ROUTED** here only global routing. Formal results identify their proof method separately.

| Key | Source |
|---|---|
| Arch | [H2T v0.3.4](../../spec/h2t_arch.md), `v2/spec/h2t_arch.md` |
| ADR | [ADR-0032](../research/ADR/ADR-0032-h2t1-core.md), including H2T-2, H2T-3 and INT04 |
| Top | `v2/asic/h2c/rtl/user_project_wrapper.v`, `v2/asic/h2c/rtl/fault_v_h2c_top.sv`, `v2/rtl/h2t/fv2_soc.sv` |
| Pins | `v2/asic/h2c/pinmap.md`, `v2/asic/h2c/cdc.md` |
| Boot | `v2/asic/h2c/README.md`, `v2/rtl/v1_zmmul_p/fault_v_loader.sv`, `v2/bringup/BRINGUP_PLAN.md` (UART frame only) |
| WB | [Wishbone draft](../../asic/h2c/wishbone.md), `v2/asic/h2c/wishbone.md` |

## Core

**THEORETICAL** · Arch §§1–3, 7–8, `v2/docs/presilicon/PRESILICON_PLAN.md` P4b and P8. One little-endian RV32IM + Zicsr hart, M and U modes, including multicycle DIV, DIVU, REM and REMU. Build with `-march=rv32im_zicsr -mabi=ilp32`. **Unsupported** are S-mode, delegation, Sv32 MMU, CLIC, hypervisor, F/D/C, A, Zifencei and architectural debug mode or triggers. FENCE retires as a no-op. FENCE.I is illegal.

| CSR | Value at reset | Meaning |
|---|---|---|
| `misa` | `0x40901100` | RV32, I, M, U, X. Writes ignored |
| `mvendorid`, `marchid`, `mhartid` | Each `0` | Read-only |
| `mimpid` | `0x00020001` | Read-only implementation ID |
| `mstatus` | `0x00001800` | MPP = M, interrupts disabled |
| `mtvec`, `mie`, `mcounteren` | Each `0` | Direct vector only. U counter access disabled |
| `mfvhalt` (`0x7C0`) | `1` | Bit 0 selects HALT_ON_TRAP |

**THEORETICAL** · Arch §§2–5, 8 and ADR. Release starts in M-mode at PC `0x00000000`. With HALT_ON_TRAP set, exceptions including EBREAK halt until reset without updating trap CSRs. Interrupts remain visible but cannot enter. H2 halt codes and `fault_addr` follow §3.1. A narrow sequencer command store can still dispatch before halt. New registers and sequencer fixes remain active.

**THEORETICAL** · Arch §§3.1–5. Install a word-aligned `mtvec` handler, then execute `csrci 0x7C0, 1`. From the next instruction, precise exceptions enter M-mode with `mepc` at the faulting instruction, `mcause` identifying the event and `mtval` as below. The instruction does not retire. Rejected MMIO is checked before dispatch. MRET restores privilege and interrupt state.

| Exception | `mtval` |
|---|---|
| Instruction, load or store misalignment or access fault, including bus and PMP denial | Target, fetch or data address |
| Illegal instruction | Instruction bits |
| EBREAK | Breakpoint PC |
| ECALL from U or M | `0` |

**THEORETICAL** · Arch §§3, 5–7. PMP has 16 entries at 4-byte granularity, initially OFF. OFF/TOR/NA4/NAPOT, R/W/X and lock until reset are supported. Lowest matching entry wins and must cover the entire access. U needs a match. Locked permissions also constrain M. MPRV selects MPP for M data accesses. PMP checks CPU fetches, loads and stores. Protect device MMIO separately because DMA and engine masters bypass PMP.

**THEORETICAL** · Arch §§5–6. CLINT provides software and timer interrupts. Both `mtime` and `mtimecmp` reset to 0, so MTIP is immediately pending. Set a future compare before enabling MTIE. At instruction boundaries priority is external, software, timer. Locally enabled interrupts require MIE in M-mode and can enter directly from U. WFI wakes on local enable and pending, retires before entry and is illegal in U when TW is set. For **software nesting**, save `mepc`, `mcause` and `mstatus`, raise the PLIC threshold or mask sources, then enable MIE. Service the source, complete its claim, restore masks and saved state before MRET.

**THEORETICAL** · Arch §6.2, ADR H2T-3 and Top. The PLIC has one M context and 8 level sources. Priorities range from 0 (disabled) to 7. Claim selects the highest enabled pending priority strictly above threshold, lowest ID on ties, or returns 0. A claimed level remains suppressed until completion. A still-high level then reasserts.

| ID | Source | ID | Source |
|---|---|---|---|
| 1 | Sequencer done pending | 5 | UART TX idle |
| 2 | Sequencer sticky error | 6 | UART RX byte valid |
| 3 | Stream input available | 7 | GPIO change pending |
| 4 | Stream output ready, always high | 8 | Sequencer bus error |

### AI engine and sequencer

**THEORETICAL** · Arch §§1, 8, [H2 architecture](H2_DATASHEET.md#architecture), Top and `v2/rtl/h2t/fv2_seq.sv`. The 12 H2 custom-0 operations remain legal in U and M with no hidden register state. They are DOT4, DOT4SU, DOT8, DOT2SAT, MUL16, MAC16, DOT4ACC, ADDSAT, ADD8SAT, SUB8SAT, QNT8 and RQNT8. The 2.0 DOT4 engine fuses bias, requantisation, ReLU and INT8 packing for convolution and dense jobs. The wrapper uses `SEQ_P=1`, `SEQ_CERT=0`. Certificate tests exercise an optional configuration.

**THEORETICAL** · Arch §§2, 5.1, 6.2, ADR INT04, `v2/spec/abi_v1.md` §3. Configure the 5 rings and 8 layer entries while idle. EPOCH clears ring history, INPUT publishes frames, RUN reuses valid frames and RELEASE frees them. CPU DMEM and scratch accesses wait during jobs. IMEM and MMIO remain available. IRQ flags below report completion and range faults.

**THEORETICAL · H2T-4 context registers, v0.4.0 pending merge** · ADR INT04. Planned idle restore of `hi`, `rd_lo` and `slot_hi`, a CERT `xmax_mem` window and an EPOCH ring mask are outside this register map. Software must preserve frames and restore matching configuration. No concurrent CPU data-memory access during jobs is planned.

## CPU memory map

**THEORETICAL** · Arch §§2, 6.1–6.3, 8 and ADR H2T-3. Byte addresses. CLINT and PLIC require aligned 32-bit words. Other widths and misalignment there give access faults. Avoid debugger reads of PLIC claim and stream pop.

| Base | Region | Offsets and access |
|---|---|---|
| `0x00000000` | IMEM | 16 KiB, fetch only for CPU |
| `0x02000000` | CLINT §6.1 | `+0x0000` MSIP, `+0x4000/4004` compare low/high, `+0xBFF8/BFFC` time low/high, one tick per core clock |
| `0x0C000000` | PLIC §6.2 | `+4 × ID` priority, `+0x1000` pending RO, `+0x2000` enable, `+0x200000` threshold, `+0x200004` read claim / write complete |
| `0x10000000`, `0x10010000` | DMEM, scratch | 16 KiB, 4 KiB respectively |
| `0x20000000` | Program status | `+0x300` legacy DMA, `+0x400` legacy accelerator job registers |
| `0x20000100` | UART §8 | TX, `+4` status bits 2 valid and 3 overrun, `+8` RX read byte or 0 if empty. Any word write to RX pops and clears overrun |
| `0x20000200` | GPIO §6.3 | Out, `+4` in, `+8` change bits 0–1, write one to clear. First 3 cycles suppressed |
| `0x20001000` | Sequencer §6.2 | `+0x8C0` read flags, `+0x410` write one to clear. Bit 0 successful completion including zero-busy commands, bit 1 bus error. EPOCH clears the separate sticky error |
| `0x20002000` | Stream | `+0` input pop, `+4` available count, `+8` output write |

**THEORETICAL** · Arch §§6.2–6.3, 8. Set wins over simultaneous clear for GPIO and sequencer flags. The single-byte RX register drops a new byte on overrun but accepts a simultaneous arrival and pop. Framing errors deliver no byte.

## Caravel interface · DRAFT

**THEORETICAL** · Pins and Top. These are `mprj_io` indices. Management still controls the pad mux. OEB high disables the user driver. Analog pins are untouched and wrapper IRQ is tied low.

| Pads | Direction at user logic | Function |
|---|---|---|
| 0–4 | Ignored | Management startup, SPI/debug |
| 5–7 | Ignored | Management reserved, optional TX on 6 |
| 8 | In | Boot and firmware UART RX, pull up |
| 9 | Out | Firmware UART TX |
| 10–11 | In | GPIO inputs 0–1, pull down |
| 12–15 | Out | GPIO outputs 0–3 |
| 16 | Out | Running, can remain high after halt |
| 17 | Out | Boot error, low under WB ownership |
| 18–37 | Ignored | Spare |

**THEORETICAL** · Pins, Top and WB. Keep `wb_clk_i` continuous and fixed. Management, bridge, loader, SoC and SRAM share it. `user_clock2` is unused. Active-high `wb_rst_i` asserts asynchronously. Allow 3 rising edges for internal release and 4 for pad drivers and LA. UART and independent GPIO inputs use 2-stage synchronization. GPIO samples can skew. Keep management LA drivers disabled and enable input sampling only after isolation is verified. LA is clamped to zero during reset. Read repeatedly with the core stopped because words can tear.

| `la_data_out` | Source |
|---|---|
| 31:0 | `debug_status` with halt cause [12:9], halted [2], program status [1:0] |
| 63:32 | `fault_pc` |
| 95:64 | `fault_addr` |
| 127:96 | Last `trap_cause` (`mcause`, bit 31 interrupt). Check `trap_seen` via WB |

### Management Wishbone

**THEORETICAL** · WB and Top. Base `0x30000000`, classic cycles, aligned 32-bit transfers, `SEL=0xf`. Hold CYC, STB and request stable through ACK sampling. The first active edge commits, the second samples ACK. A held request repeats on the third. Invalid requests still acknowledge, set error and return zero on reads.

| Offset | Access | Register and bits |
|---|---|---|
| `0x00` | RW | CTRL [0] WB owner, [1] run, [2] soft reset pulse |
| `0x04` | R / W1C | STATUS [0] running, [1] boot_error, [2] halted, [3] trap_seen, [4] error, [5] output overflow, [6] seq_busy. Only [5:4] clear on write one |
| `0x08` | RW | LOAD_ADDR, next SoC byte address |
| `0x0C` | W | LOAD_DATA, advances by 4 bytes on acceptance |
| `0x10` | W | STREAM_IN, enqueue word |
| `0x14` | R | STREAM_OUT, pop oldest result |
| `0x18` | R | LEVEL [0] input occupied, [10:8] output count 0–4 |
| `0x1C` | R | ID `0x46563201` |

**THEORETICAL** · WB. In either boot mode wait for running, then poll LEVEL bit 0 clear before writing. It covers the bridge holding word only, excluding the SoC's 64 entries. Poll [10:8] nonzero before reading. Empty pops and rejected pushes set error. The 4-word output FIFO drops the newest result on overflow without a simultaneous pop. Check overflow even though CPU output is always ready. Core reset flushes queues. Halt preserves them.

### Boot and restart

**THEORETICAL** · Boot, Pins, Top and WB. Reset selects UART. For host TX drive pad 8 directly with the management jumper removed. For management TX connect 6 to 8 externally with no competing driver. Configure the mux, enable the user interface and wait for idle high. Send 8N1, LSB first, 217 WB clocks per bit. Keep in-frame gaps below 25,000,000 clocks.

| UART field | Wire order |
|---|---|
| Sync | Hex `46 56 01 00` |
| Length | Little-endian 16-bit count of 1–4096 words |
| Payload | Little-endian 32-bit words starting at IMEM zero |
| CRC | Little-endian CRC-32 of payload only, `zlib.crc32` |

**THEORETICAL** · Boot and Top. Writes precede CRC acceptance. On success the loader zero-fills remaining IMEM and releases the core. Initialize other memories in firmware. Monitor running and boot_error. There is no loader ACK. Resend the entire frame after error and reset before reloading after success.

**THEORETICAL** · WB. Wishbone needs no jumper. Keep RX high until management claims ownership. Read ID, clear stale flags with `STATUS=0x30`, then write `CTRL=1` for WB hold. The previous owner can finish a write on the handoff edge. Set LOAD_ADDR to `0` for IMEM and `0x10000000` for DMEM. Write all required words through LOAD_DATA, low byte in bits [7:0]. There is no scratch access, CRC, readback or automatic fill. Check STATUS and reload on error. From hold write `CTRL=3` to run. Direct UART-to-run is illegal. `CTRL=5` resets to WB hold and `CTRL=4` resets to UART sync. Ownership changes and soft reset clear the load address and preserve SRAM.

## Physical implementation

**SYNTH** · `fault_v_h2c_top`, TT 25 °C, 1.80 V, 40 ns pre-PnR. Standard-cell area excludes macros. Slack is worst setup / hold. Each receipt is the run's `meta.json`.

| Netlist | Area (µm²) | Flops | Slack (ns) | Run ID |
|---|---:|---:|---|---|
| `h2c_s2` before bridge | 828,384.48 | 8,927 | +12.9007 / +0.0972 | `p5_h2c_synth_20261218T105218Z_cc0a67` |
| `h2c_s3` with Wishbone | 940,011.54 | 11,291 | +13.1354 / +0.0972 | `p5_h2c_synth_20261218T113622Z_164d5f` |
| `h2c_s4` current RTL (H2T-4, H2T-5) | 942,194.88 | 11,334 | +12.6376 / +0.0972 | `p5_h2c_synth_20261218T190616Z_28805d` |

**ROUTED · global route only** · `p5_h2c_grt_20261218T114523Z_a65598/meta.json`. Both trials used **pre-bridge `h2c_s2`**. The `h2c_k5` trial failed congestion with overflow 7,813. The `h2c_c1` floorplan, 2,903 × 3,506 µm within the 2,920 × 3,520 µm Caravel user area, passed with overflow 0 and wirelength 11,565,207 µm. The note naming `h2c_c3` supplies no bridge route result.

<!-- IMPL:BEGIN -->
**Detailed route, signoff, DRC/LVS, precheck: not done yet.** No H2C operating frequency or power rating is established.
<!-- IMPL:END -->

## Design for test

**H2C scan (not in the routed netlist).** SYNTH: 8 chains on `h2c_s4`, 7 × 1,417 + 1 × 1,415 = 11,334 scan cells (every flop). SIM: chain flush PASS, `p4_h2c_scan_flush_20261218T191346Z_892e29` (earlier h2c_s3: 11,291 cells, `p4_h2c_scan_flush_20261218T121034Z_c02647`). See `v2/asic/h2c/dft/RESULTS.md`. Scan-off equivalence and ATPG on H2C: not done.

H2D method evidence (separate netlist):

| Class | H2D result | Receipt |
|---|---|---|
| SYNTH | 8 chains, 7 × 912 plus 1 × 908 = 7,292 scan cells, SRAM excluded | Scan insertion section |
| SIM | Unique chain delays matched | `p4_scan_flush_20261217T120134Z_c053a2` |
| SYNTH · eqy | Scan disabled, 60,181/60,181 equivalence points proved against synthesized H2 | In worktree `wt-p1eqy` · `p1_eqy_equiv_h2d_20261217T112517Z_d188d5e/summary.json` |

## Verification status

**SIM** · [H2T-3 results](../../verify/h2t/RESULTS_H2T3.md), with [stage history](../../verify/h2t/RESULTS_H2T1.md) and [H2T-2](../../verify/h2t/RESULTS_H2T2.md). These suites exercised H2T independently of the harness. See `v2/evidence/runs/regress_h2t3_20261218.log` for return codes. Firmware rows use the successful retries after the idle RX bench fix.

| Suite | Result | Run ID |
|---|---|---|
| core | Machine traps, CSRs and CLINT 11/11 | `h2t3_core_20261218T043339Z_7da06e` |
| core2 | Divide, U and PMP 15/15 | `h2t3_core2_20261218T043315Z_63e452` |
| core3 | PLIC, nesting, UART and GPIO 9/9 | `h2t3_core3_20261218T043245Z_033bab` |
| div | 200,000 random, 0 errors, maximum 17 unit cycles | `h2t3_div_20261218T043421Z_496860` |
| pmp | 50,000 random, 0 mismatches | `h2t3_pmp_20261218T043437Z_b1ac8b` |
| directed | Sequencer fixes 6/6, H2 negative control fails | `h2t3_directed_20261218T043451Z_3d239d` |
| soc C08 | H2 = H2T, 258,532 cycles, 12/12 hops | `h2t3_soc_20261218T043535Z_2a08c3` |
| cert B9 | H2 = H2T, 668,298 cycles, 12/12 hops | `h2t3_cert_20261218T043635Z_6adde8` |
| legacy | PASS | `h2t3_legacy_20261218T043746Z_aaac41` |
| jobs | PASS | `h2t3_jobs_20261218T044406Z_08a573` |
| fw Verilator | Plain 3/3, flat and GAP each 16/16 windows, RX tied idle | `h2t3_fw_20261218T050817Z_1958d3`, `h2t3_fw_20261218T052532Z_c96e4c`, `h2t3_fw_20261218T052917Z_453d37` |
| isa | **rc=1**. Random differential 30 programs, 10,174 retired, 0 mismatches. The 5 frozen H2 cases expect illegal halts for DIV, DIVU, REM, REMU and CSRRW, now legal | `h2t3_isa_20261218T044702Z_e7275f` |
| arch | **rc=1**. 40 PASS, 15 privileged signatures without references, 7 branch/JAL images too large for IMEM | `h2t3_arch_20261218T045012Z_57ae35/results.json` |
| arch split | 147/147 available splits passed. Oversized individual JAL blocks remain outside coverage | `h2t3_arch_20261218T045547Z_dfc2a7/results.json`, H2T-1 offline arch report |

### Formal checks

| Method | Scope and result | Receipt |
|---|---|---|
| BMC | H2T-2 CPU instruction and consistency 48/48. ALTOPS substitutes M arithmetic, checking control and writeback | `h2t2_formal_20261217T131247Z_d98f67` |
| BMC | H2T-2 CSR, trap and PC 33/33. CPU checks carried forward unchanged per ADR | `h2t2_csr_20261217T130016Z_f185ba` |
| Unbounded ABC PDR | H2T-3 PLIC and I/O passed. UART input abstracted as byte events | `h2t3_formal_20261218T110323Z_7c8c15` · `h2t3_plic/status`, `h2t3_io/status` |

### H2T on the FPGA board (PYNQ-Z2)

**BOARD_MEASURED** · target `fv2-pynq-h2t-k4_62` (status APPROVED, [ADR-0035](../research/ADR/ADR-0035-h2t-board-target.md), `v2/contracts/fv2-pynq-h2t-k4_62.target.json`), 2026-12-19. This is the H2T core with the FPGA PL wrapper at FCLK0 62.5 MHz, not H2C and not silicon. Board cycle counts include Python host pacing and are not SoC cycle counts. Evidence: `v2/evidence/h2t_board/board/`.

| Run | Result |
|---|---|
| Speech test, 12,000 windows | PC oracle check PASS, 0 class / 0 logit mismatches |
| C08 | hardware CRC 380d3327, equal to the H2T-6 simulation |
| Interrupt self-test | result word 0x600D0007, halt cause 9 (EBREAK), equal to simulation |
| 30-minute stress | 1,398,000 windows, 699/699 segments, 0 mismatches |

### H2C core-top tests

**SIM** · Standalone core top: RTL, plus zero-delay gate level on the synthesized netlist where marked (no timing, no routed netlist yet). See `meta.json` and `verdict.txt` in each run and `results.txt` for the WB and image suites. Management firmware, pad mux and powered Caravel remain open.

| Suite | Result | Run ID |
|---|---|---|
| WB | Boot, GPIO, divide, DOT4, EPOCH, stream and UART regression 10/10 | `p5_h2c_wb_20261218T111708Z_cd7444` |
| Gate level (zero delay, synthesized `h2c_s3`) | UART boot + echo PASS | `p5_h2c_echo_gls_20261218T153111Z_0294fb` |
| Gate level (zero delay, synthesized `h2c_s3`) | Wishbone boot, GPIO, divide, DOT4, EPOCH, stream 9/9 (first run 8/9 kept: bench wait too short at 217 clk/bit) | `p5_h2c_wb_gls_20261218T153741Z_20de06` |
| RTL rerun after H2T-4/H2T-5 | echo PASS, images 10/10, WB 10/10 | `p5_h2c_echo_20261218T190637Z_df980d`, `p5_h2c_images_20261218T190654Z_2e722b`, `p5_h2c_wb_20261218T190748Z_d2fdb7` |
| Gate level, synthesized `h2c_s4` (current RTL) | echo PASS, Wishbone 9/9 | `p5_h2c_echo_gls_20261218T190840Z_8c90ce`, `p5_h2c_wb_gls_20261218T191107Z_be29f4` |
| UART echo | PASS | `p5_h2c_echo_20261218T111800Z_87606b` |
| UART images | Includes bad CRC, echo, GPIO, divide, DOT4 and EPOCH, 10/10 | `p5_h2c_images_20261218T111814Z_9edfc0` |
