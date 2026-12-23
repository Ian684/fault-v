# Fault-V H2C · preliminary datasheet

**Pre-silicon tape-out candidate. No silicon has been fabricated.** H2C pairs the H2T core with the Caravel `user_project_wrapper`. The core (`so3`) and the wrapper (`ws3`) passed the project's sign-off chain at 25 MHz, TT, 25 °C, 1.80 V. A shuttle would **not accept this layout as it is**: the precheck refuses OpenRAM macros, and all 18 memories are OpenRAM. The layout and the pin map are final since 2026-12-23, as a finished study ([ADR-0039](../research/ADR/ADR-0039-h2c-final.md)). See [H2C limitations](LIMITS.md#h2c) before planning bring-up.

### Reading the evidence

Each class and source covers its paragraph and following table unless a row supplies its own. Paths start at the repository root. Run IDs expand to `v2/evidence/runs/<id>/`. Names, revisions, section numbers and run IDs identify records. **THEORETICAL** describes the design, **SIM** simulation, **SYNTH** the synthesized netlist and **ROUTED** the routed and extracted layout. Formal results identify their proof method separately.

| Key | Source |
|---|---|
| Arch | [H2T v0.3.4](../../spec/h2t_arch.md), `v2/spec/h2t_arch.md` |
| ADR | [ADR-0032](../research/ADR/ADR-0032-h2t1-core.md), including H2T-2, H2T-3 and INT04 |
| Top | `v2/asic/h2c/rtl/user_project_wrapper.v`, `v2/asic/h2c/rtl/fault_v_h2c_top.sv`, `v2/rtl/h2t/fv2_soc.sv` |
| Pins | `v2/asic/h2c/pinmap.md`, `v2/asic/h2c/cdc.md` |
| Boot | `v2/asic/h2c/README.md`, `v2/rtl/v1_zmmul_p/fault_v_loader.sv`, `v2/bringup/BRINGUP_PLAN.md` (UART frame only) |
| WB | [Wishbone map](../../asic/h2c/wishbone.md), `v2/asic/h2c/wishbone.md` |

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

## Caravel interface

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

**THEORETICAL** · `v2/asic/h2c/wrapper/user_defines.v`, Pins. Power-on modes: 9 and 12–17 user output, 8 management input with pull-up, 10–11 and 18–37 management input with pull-down, 5–7 management input without pull. A pull works only in a management mode. The wrapper reads `io_in` in both modes, so UART boot needs no management firmware for pad 8.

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

### Sign-off

**ROUTED** · KLayout DRC, antennas, OpenRCX at three RC corners, OpenSTA, static IR, Netgen LVS with a shifted-pin control that must fail, dummy fill with its density, grid, FOM and interlayer DRC screens. Clock 40 ns. Slack lists minimum / nominal / maximum RC.

| | Core `fault_v_h2c_top` | Wrapper `user_project_wrapper` |
|---|---|---|
| Receipt | `p5_h2c_signoff_so3_20261222T142706Z_782b713` | `p5_h2c_signoff_ws3_20261222T222343Z_3082211` |
| Verdict | PASS | PASS |
| Setup slack (ns) | +11.105 / +10.863 / +10.663 | +10.947 / +10.691 / +10.483 |
| Hold slack (ns) | +0.196 / +0.198 / +0.199 | +0.197 / +0.198 / +0.199 |
| Slew / capacitance violations | 0 / 0 | 0 / 0 |
| DRC / antenna / LVS errors (control) | 0 / 0 / 0 (71) | 0 / 0 / 0 (185) |
| Worst static IR drop, both supply nets (mV) | 0.461 | 3.390 |
| GDS SHA-256 before dummy fill | `ccb32193cf0e3a8afd9c4570cdc01d22558cd92a194e6d37be0848a9ee80fe6d` | `6231972817146b851570c2bcf6140969eccf4f6981f054e59de79acd358a14fa` |

The wrapper in detail, written by `fill_impl.py`:

<!-- IMPL:BEGIN -->

| Implementation | Value | Evidence | Source file | SHA-256 |
|---|---:|---|---|---|
| Metric screen | PASS | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Die area (mm²) | 10.278 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Core area (mm²) | 9.171 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Standard-cell area (mm²) | 1.160 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Macro area (mm²) | 5.122 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Instance utilisation (fraction) | 0.684931 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Instances | 409,654 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Standard cells | 162,947 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Macros | 18 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Fillers | 246,689 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Antenna diodes | 17,392 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Sequential cells | 11,338 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3.json` | `b59937529372ee4397fcc0dc4a31d40306c3de81439e543af5c49e5cd996ce24` |
| Flops | not available | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Setup WS (ns) · aggregate | +10.483 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Hold WS (ns) · aggregate | +0.197 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max slew violations · aggregate | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max cap violations · aggregate | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max fanout violations · aggregate | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Setup WS (ns) · max_tt_025C_1v80 | +10.483 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Hold WS (ns) · max_tt_025C_1v80 | +0.199 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max slew violations · max_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max cap violations · max_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max fanout violations · max_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Setup WS (ns) · min_tt_025C_1v80 | +10.947 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Hold WS (ns) · min_tt_025C_1v80 | +0.197 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max slew violations · min_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max cap violations · min_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max fanout violations · min_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Setup WS (ns) · nom_tt_025C_1v80 | +10.691 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Hold WS (ns) · nom_tt_025C_1v80 | +0.198 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max slew violations · nom_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max cap violations · nom_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Max fanout violations · nom_tt_025C_1v80 | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| KLayout DRC errors | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| LVS errors | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| LVS negative-control errors | 185 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Antenna violations | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Antenna violating nets | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Worst static IR drop (mV) | 3.390 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Total power estimate (mW) | 49.5 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/metrics/ws3_sta.json` | `0787d0134c9d866333b55f7e2122a4a03c7e5c95f6ea3b058d8a7ad7ec2d67a0` |
| Sliding density | PASS | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| Dummy grid | PASS | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| FOM geometry | PASS | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| BEOL fill DRC items | 0 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| BEOL fill DRC categories | 155 | ROUTED | `v2/evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |

<!-- IMPL:END -->

### Other corners

**ROUTED** · `pvt/pvt.log` and `pvt/ocv5.txt` of both receipts, stricter than the verdict. Standard cells at SS 100 °C 1.60 V and FF −40 °C 1.95 V. The SRAM model stays TT, the only one there is. Worst setup / hold slack in ns at 40 ns. The derate is 5 % early and late on cells and wires. SS shows 324 slew markers on SRAM address and mask pins against the 0.04 ns range of the TT model, in all four columns. No capacitance violation.

| Cells · RC | Core | Core, derated | Wrapper | Wrapper, derated |
|---|---:|---:|---:|---:|
| TT · min | +11.105 / +0.197 | +10.415 / +0.150 | +10.947 / +0.197 | +10.237 / +0.153 |
| TT · nom | +10.863 / +0.198 | +10.143 / +0.158 | +10.691 / +0.198 | +9.951 / +0.168 |
| TT · max | +10.663 / +0.199 | +9.917 / +0.024 | +10.483 / +0.199 | +9.717 / +0.094 |
| SS · min | +2.576 / +0.615 | +1.280 / +0.421 | +2.491 / +0.631 | +1.167 / +0.454 |
| SS · nom | +2.165 / +0.628 | +0.822 / +0.266 | +2.069 / +0.632 | +0.695 / +0.494 |
| SS · max | +1.864 / +0.518 | +0.481 / +0.029 | +1.761 / +0.635 | +0.347 / +0.538 |
| FF · min | +14.160 / +0.030 | +13.702 / +0.016 | +13.957 / +0.039 | +13.486 / +0.025 |
| FF · nom | +13.984 / +0.032 | +13.504 / +0.016 | +13.771 / +0.040 | +13.278 / +0.025 |
| FF · max | +13.821 / +0.033 | +13.321 / +0.016 | +13.602 / +0.041 | +13.088 / +0.015 |

### Power

**ROUTED with SIM activity** · core `so3`, TT, 25 MHz, `p6_h2c_gls_gate_20261222T123247Z_85e947`. A zero-delay run of the speech model on the routed netlist gave the 64 reference words. Milliwatts at nominal RC, range over RC in brackets.

| State | Total | SRAM | Clock | Sequential | Combinational |
|---|---:|---:|---:|---:|---:|
| Speech inference | 50.64 (50.15–51.11) | 25.17 | 12.32 | 11.34 | 1.81 |
| Waiting for input | 48.78 (48.39–49.15) | | | | |

Without a workload the tool gives 48.92 mW, and 56.6–127.0 mW for a global activity of 0.05–0.5. Average electromigration on the narrowest wires reaches 14.7 % of the limit, 15.2 % with the speech activity. In the wrapper `ws3` it reaches 59.7 %, at a via stack with nine cuts that the screen counts as one. At maximum RC, TT, setup still meets a 25 ns clock (+3.16 ns) and a 20 ns clock (+0.66 ns). These sweeps are not a rating. SRAM energy is the vendor's clock-driven number. Glitches, pads and the harness are not included.

### Equivalence and precheck

**ROUTED** · The SRAM layout is not quite the released OpenRAM macro. One strip of metal 2, 0.14 × 42.62 µm in `control_logic_r`, is missing. It was connected to nothing, and a script of the 1.0 project removed it in week 25 (`final/scripts/H0/week25_closure_scripts/trim_orphan_macro.py`). The other 38 layers and all texts are the same (`p5_h2c_identity_20261223T051457Z_bb27e8`).

**Formal** · RTL equals the synthesized netlist `h2c_s4`, 12,565 of 12,565 cones, `p1_eqy_rtl_20261222T065322Z_b23ff1d`. That netlist equals the routed core netlist of `so3`, 12,565 of 12,565, `p1_eqy_route_20261222T122311Z_e7b5f99`, with an inverted gate found in `p1_eqy_route_bad_20261222T122313Z_5e07810`. In the wrapper all 80,505 core cells and 81,232 nets are the same and the shell matches its RTL at 350 of 350 points, with three controls found (`equiv.json` of the wrapper receipt). SRAMs are black boxes. The wrapper proof read the netlist of routing run `h2c_r106`. The signed-off netlist of `so3` has the same 116,562 cells and nets and differs only in fill and decoupling cells (`p5_h2c_identity_20261223T051457Z_bb27e8`, two controls found).

**ROUTED** · ChipFoundry's `cf_precheck`, unchanged source, run on the wrapper GDS without its Docker image (`precheck/precheck.json`). Passed: `gpio_defines`, `illegal_cellname_check`, `klayout_feol`, `klayout_met_min_ca_density`, `klayout_offgrid`, `klayout_pin_label_purposes_overlapping_drawing`, `klayout_zeroarea`, `lvs`, `oeb`, `rom_image_check`, `spike_check`, `topcell_check`, `xor`. **Failed: `openram_sram_check`**, 161 OpenRAM cells, **and `klayout_beol`**, 264 markers of one contact rule (`MR_mcon.CON.10`), all of them inside the OpenRAM macro. `oeb` ran after the sign-off with the approved pad modes, no warning or error on any of the 38 pads; three controls are found (`p5_h2c_precheck_cvc_20261223T001512Z_99eea7`).

**ROUTED** · Electrical rule check (CVC 1.1.7, inside the LVS group of the precheck; it does not decide that group). With the official supply file it reports 3,584 floating inputs and nothing else: the SRAMs are black boxes in the extracted netlist, and the floating nets are exactly the 896 used SRAM outputs and one inner net of each buffer behind them. With the SRAM outputs declared as driven it reports 0. A removed buffer and a cell with swapped supplies are found. The inside of the SRAMs is not checked.

**ROUTED** · Magic rule check, an optional check of the same precheck (`magic_drc`, full rule set): **FAIL, 2 markers** in the whole wrapper, both met4.5b beside an SRAM. The script replaces the SRAM by the PDK's abstract, whose metal 4 blockage counts as one wide metal. The real metal 4 is 1.05 and 1.14 um away, where 0.30 um is required, and with the SRAM as drawn both places have 0 markers. All other rules have 0 markers, also the tap distances for latch-up (LU.2, LU.3). A drawn spacing error, tap cells without their diffusion and a plate too close to the real SRAM are found (`p5_h2c_magic_drc_20261223T003305Z_aeb65d`).

## Design for test

**H2C scan (not in the routed netlist).** SYNTH: 8 chains on `h2c_s4`, 7 × 1,417 + 1 × 1,415 = 11,334 scan cells (every flop). SIM: chain flush PASS, `p4_h2c_scan_flush_20261218T191346Z_892e29` (earlier h2c_s3: 11,291 cells, `p4_h2c_scan_flush_20261218T121034Z_c02647`). See `v2/asic/h2c/dft/RESULTS.md`. Formal: with scan off the scan netlist is the synthesized netlist (79,340 logic cells, 11,334 flops, 18 SRAMs, 169 outputs, three controls found), `p4_h2c_scan_off_equiv_20261222T135940Z_522c1a6`.

**SIM** · Stuck-at test patterns from the project's own generator (`v2/asic/h2d/atpg/`), checked in Icarus Verilog with injected faults, `p4_atpg_20261222T135713Z_c192521`. Clock, set and scan pins of flops and the SRAM pins are outside the fault list.

| Netlist and SRAM outputs | Faults | Detected | Fault coverage | Patterns |
|---|---:|---:|---:|---:|
| H2C, controllable | 624,238 | 620,075 | 99.33 % | 8,598 |
| H2C, unknown | 624,238 | 588,851 | 94.33 % | 8,697 |
| H2D, controllable | 465,836 | 462,792 | 99.35 % | 5,272 |
| H2D, unknown | 465,836 | 431,704 | 92.67 % | 5,414 |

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

**SIM** · Standalone core top: RTL, plus zero-delay gate level where marked (no timing). See `meta.json` and `verdict.txt` in each run and `results.txt` for the WB and image suites. Management firmware, pad mux and powered Caravel remain open.

| Suite | Result | Run ID |
|---|---|---|
| WB | Boot, GPIO, divide, DOT4, EPOCH, stream and UART regression 10/10 | `p5_h2c_wb_20261218T111708Z_cd7444` |
| Gate level (zero delay, synthesized `h2c_s3`) | UART boot + echo PASS | `p5_h2c_echo_gls_20261218T153111Z_0294fb` |
| Gate level (zero delay, synthesized `h2c_s3`) | Wishbone boot, GPIO, divide, DOT4, EPOCH, stream 9/9 (first run 8/9 kept: bench wait too short at 217 clk/bit) | `p5_h2c_wb_gls_20261218T153741Z_20de06` |
| RTL rerun after H2T-4/H2T-5 | echo PASS, images 10/10, WB 10/10 | `p5_h2c_echo_20261218T190637Z_df980d`, `p5_h2c_images_20261218T190654Z_2e722b`, `p5_h2c_wb_20261218T190748Z_d2fdb7` |
| Gate level, synthesized `h2c_s4` (current RTL) | echo PASS, Wishbone 9/9 | `p5_h2c_echo_gls_20261218T190840Z_8c90ce`, `p5_h2c_wb_gls_20261218T191107Z_be29f4` |
| Gate level, routed `so3` | Speech model, 4 hops, 64 of 64 words, classes 5, 2, 5, 3 as in RTL | `p6_h2c_gls_gate_20261222T123247Z_85e947` |
| Gate level with wire and cell delays (SDF), routed `so3`, 25 MHz | The same 4 hops at TT, FF and SS: all outputs right, no timing violation. Controls at SS: with a 30 ns clock 6 timing violations are reported (first hop wrong or missing), with a 20 ns clock the first hop never comes. xsim ignores the wire entries of an SDF file, so they are added to the receiving cells; three clock buffers measured in every run match the file. The SRAM model keeps its own fixed delay | `p1_h2c_sdf_tt_nom_20261222T185543Z_eb4179`, `p1_h2c_sdf_ff_min_20261222T185423Z_840fe5`, `p1_h2c_sdf_ss_max_20261222T185304Z_a0b090` |
| UART echo | PASS | `p5_h2c_echo_20261218T111800Z_87606b` |
| UART images | Includes bad CRC, echo, GPIO, divide, DOT4 and EPOCH, 10/10 | `p5_h2c_images_20261218T111814Z_9edfc0` |
