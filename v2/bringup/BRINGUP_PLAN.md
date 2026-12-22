# H2C first-silicon bench sequence

Use the [owner gates and commands](README.md) before any session. Record pass,
fail, blocked or inapplicable per step. Stop at the first unexpected result,
save traces and diagnose before advancing. On unsafe power, heat or contention,
isolate drivers and shut down using the approved sequence immediately.

Use the [H2C datasheet](../docs/datasheet/H2C_DATASHEET.md) and
[open limits](../docs/datasheet/LIMITS.md#h2c). H2 so2 routed timing and
power are comparison points only. For
H2C the [wrapper](../asic/h2c/rtl/user_project_wrapper.v),
[core top](../asic/h2c/rtl/fault_v_h2c_top.sv) and
[H2T v0.3.4](../spec/h2t_arch.md) govern RX, ISA and traps. All functional
expectations below are **THEORETICAL** RTL definitions or derived test vectors
unless explicitly tagged. All physical results and unspecified tolerances,
timeouts and limits are **to be measured**. A missing safety limit blocks power.

## Receipt key and management map

These **SIM** receipts cover standalone H2C core-top RTL. All pad observations,
management code, wrapper LA reads, real clock rates and board steps are **not simulated**.

* **WB** — [p5_h2c_wb_20261218T111708Z_cd7444](../evidence/runs/p5_h2c_wb_20261218T111708Z_cd7444/results.txt),
  10/10 including the [bus tests](../asic/h2c/tests/tb_h2c_wb.sv) and idle-bridge UART echo.
* **Echo** — [p5_h2c_echo_20261218T111800Z_87606b](../evidence/runs/p5_h2c_echo_20261218T111800Z_87606b/verdict.txt),
  UART echo PASS.
* **Images** — [p5_h2c_images_20261218T111814Z_9edfc0](../evidence/runs/p5_h2c_images_20261218T111814Z_9edfc0/results.txt),
  10/10 UART cases including a separate rejected frame.

[Wishbone map](../asic/h2c/wishbone.md) at management byte base `0x30000000`.
Use classic aligned 32-bit transfers with SEL=0xf. Hold CYC, STB, address,
WE, SEL and data stable through ACK sampling. Edge one commits, edge two
samples ACK, a held request repeats on edge three. Invalid requests still
ACK, return zero and set error. Bound all waits with an external watchdog.

| Offset | Access | Register |
|---|---|---|
| 0x00 | RW | CTRL [0] WB owner, [1] WB run, [2] reset pulse reads zero |
| 0x04 | R/W1C | STATUS [0] running, [1] boot_error, [2] halted, [3] trap_seen, [4] error, [5] output overflow, [6] seq_busy |
| 0x08 | RW | LOAD_ADDR next SoC byte address |
| 0x0c | W | LOAD_DATA word, advances by four on acceptance |
| 0x10 | W | STREAM_IN enqueue |
| 0x14 | R | STREAM_OUT pop oldest |
| 0x18 | R | LEVEL [0] input occupied, [10:8] output count 0–4 |
| 0x1c | R | ID 0x46563201 |

## Ordered gates

1. **Unpowered inspection and continuity (not simulated).** Confirm die variant, orientation,
   board revision, BOM, solder joints, decoupling, connectors, jumpers and
   [approved pad assignments](../asic/h2c/pinmap.csv) against the released schematic.
   With cables and supplies isolated, check each rail to ground and adjacent
   rails for shorts, then continuity to supply pins, returns and each accessible
   signal. Record settled resistance and compare with the approved board reference.
   Pass only with all expected paths present and no unexplained bridges or opens.
   Resistance limits are to be measured.

2. **Power with reset asserted (not simulated).** Obtain the board and shuttle rail order,
   allowed ramps, pad levels, per-rail current limits and shutdown order first.
   These are to be measured and approved by the owner. Keep probes high impedance
   and external drivers disconnected. Establish common ground, preset limits
   with outputs off, assert wb_rst_i and enable rails individually in approved
   order. Check voltage at load, inrush and settled current before each next
   enable. Verify harness isolation before management reads or driving across
   power domains. Pass only with all rails in their approved bands, no limiting,
   back-power or abnormal heating. H2 TT **ROUTED** uses 1.80 V at 25 °C.
   This supplies no H2C ramp, pad rating or current limit.

3. **Clock and reset (physical checks not simulated, reset default in WB).**
   Check continuous wb_clk_i at the approved start point
   through stabilization and reset, with RX idle high once powered. user_clock2
   is unused. Verify frequency, duty and integrity against board limits before
   releasing active-high wb_rst_i. Per [CDC](../asic/h2c/cdc.md), internal reset
   releases after three rising edges, wrapper outputs after four. Expect user
   drivers disabled and LA clamped to zero until active. Check accessible
   signals with the mux state recorded. Do not infer internal edge timing from
   management startup delay. Pass on stable clock, clean release and no early
   drive. Recheck after every reset.

4. **Management handoff (not simulated).** Boot management flash using
   [h2c_boot.c](../asic/h2c/tests/h2c_boot/h2c_boot.c) as the external-host
   scaffold or [main.c](mgmt/main.c) for WB (not compiled). Preserve startup
   pads 0–4. Remove the 6→8 jumper for host TX or WB. Keep RX high through
   WB takeover. UART can boot first and finish a write on the handoff edge.
   Select user input pull-up on 8, pull-downs on 10–11, user outputs on 9
   and 12–17. Call GPIOs_loadConfigs(), then User_enableIF(), then signal
   management GPIO ready high. Extend management firmware for LA reads with
   la_oenb all ones and input sampling enabled. Pass when ready, 8 and 9 high,
   16 (running) and 17 (boot_error) initially low, with no competing drivers.
   Capture this transition before automatic WB boot. LA cannot start boot.
   For UART wait at least two idle bit periods. Separately test management TX
   with 6→8 fitted, host disconnected, pad 6 management output, UART_enableTX
   and binary TX-ready writes of the same K frame. Verify divider and capture
   both lines. This sender is **not simulated** and requires separate firmware.

5. **Boot paths.** Run each from hardware reset and step 4.

   **5A. UART (Images, separate bad and good K runs).** Capture pads 8, 9, 16,
   17 before sending. Use idle-high 8N1 LSB first, 217 WB clocks per bit
   (nominal 115200 baud at 25 MHz per H2C README). Verify actual bit time.
   Keep gaps below 25,000,000 clocks during a frame. The
   [loader](../rtl/v1_zmmul_p/fault_v_loader.sv) expects 46 56 01 00, LE16
   count of 1–4096 words, LE32 payload from IMEM zero, LE32 reflected CRC32
   over payload only (0xEDB88320, initial and final XOR 0xFFFFFFFF).
   Send k.hex with --bad-crc. Require boot_error=1, running=0 and TX idle.
   Resend the entire good frame without reset (same-session retry **not simulated**).
   Require boot_error=0, running=1
   and one K (0x4B) from firmware after the remaining 4092 words are cleared.
   There is no loader ACK. Writes precede CRC validation. Reset and repeat
   handoff for each fresh UART trial, even after a halt.

   **5B. Wishbone (WB).** Read ID first, stop unless 0x46563201 and CTRL=0.
   Clear stale flags with STATUS=0x30, then write CTRL=1 for WB hold.
   Require STATUS=0. Only bits 4 and 5 accept W1C. Never write back a
   STATUS sample. WB tests 0x10 and 0x20 separately, combined startup
   clear **not simulated**. Error persists until W1C or hardware reset.

   In hold write LOAD_ADDR=0x10000000 then LOAD_DATA=1 for the stream
   increment. Require LOAD_ADDR=0x10000004. For every WB image,
   write LOAD_ADDR=0 then each IMEM word to LOAD_DATA, low byte in [7:0].
   Check LOAD_ADDR=4 × word count and STATUS=0 before release. Each region
   is 16 KiB, last aligned offset 0x3ffc. No scratch, CRC, data readback
   or zero fill. Initialize all required words. WB rejects a write beyond
   IMEM without advancing. On error record STATUS, clear bit 4 in hold,
   reload completely and recheck (recovery **not simulated**).

   Write CTRL=3 from WB hold only. Expect PC zero, running=1, boot_error=0.
   Require K on TX for k.hex. For EBREAK images expect running and halted
   together. Pad 8 remains firmware RX. WB tests CTRL=5 back to hold
   (CTRL reads 1, STATUS and LEVEL zero), then CTRL=0 to UART, requiring a
   fresh frame. **Not simulated** here are direct UART-to-run rejection,
   CTRL=1 to re-hold from run and CTRL=4 to restart UART sync. CTRL=0
   while already in UART leaves loader state alone. Soft reset and ownership
   changes clear LOAD_ADDR and preserve SRAM.

   **5C. Paced stream (WB boot in WB, streaming after UART boot not simulated).**
   Load [stream.hex](mgmt/stream.hex) and the DMEM increment via 5B.
   The [test program](../asic/h2c/tests/run_wb.py) pops at CPU 0x20002000,
   adds DMEM[0], writes 0x20002008 and loops. Use one producer and consumer.
   After running, send 64 words `0xffffffff - i * 0x01020305` for i=0…63
   in groups of four. Before each STREAM_IN wait for LEVEL[0]=0. This bit
   covers one bridge word and excludes the 64 SoC slots. For each group wait
   for LEVEL=0x400 and STATUS=1. Pop only with LEVEL[10:8] nonzero. Require
   four ordered inputs plus one modulo 2³² and LEVEL=0x300, 0x200, 0x100,
   0 after successive reads. Finish with LEVEL=0 and STATUS=1. Drain other
   workloads promptly, checking overflow before accepting results.

   **Negative controls (WB, separate from the C smoke test).** Withhold
   pops while sending 0…4 to the increment loop. Expect LEVEL=0x400,
   STATUS=0x21, results 1…4 only. A full FIFO drops the newest unless
   popping concurrently. Clear with STATUS=0x20 and require STATUS=1.
   An empty pop returns zero and sets error. With K parked, 65 inputs
   fill SoC and bridge (LEVEL=1), the next is rejected. Check error and
   clear with STATUS=0x10 after each rejection. A halt preserves queues.
   Core reset flushes queues and overflow. Simultaneous overflow wins
   over W1C (collision **not simulated**).

6. **Firmware RX (Echo, Images, WB idle).** UART boot echo.hex. After running, send 0x5A,
   wait for 0x5B, then send 0xC3 and require 0xC4.
   Pad 8 now feeds firmware. Poll 0x20000104 bit 2, read 0x20000108,
   write a full word there to pop, then transmit byte plus one modulo 256
   at 0x20000100. The holding register is one byte. Bit 3 means overrun
   and clears on pop. Require running high, boot_error low and no halt.

   **GPIO (Images and WB), LA capture (not simulated).** For gpio.hex
   set pads [11:10] before execution and hold through halt.
   Test each input combination separately. The image reads 0x20000204,
   duplicates the pair into both halves of the nibble at 0x20000200 and
   executes EBREAK. Require [15:12] = 0, 5, A, F respectively for inputs
   0, 1, 2, 3. The inputs synchronize independently. Read LA repeatedly
   until identical with firmware stopped or parked. Separate reads can tear.

   | LA bits | Acceptance and interpretation |
   |---|---|
   | 31:0 | debug_status[12:9] halt cause, [2] halted, [1:0] program status. For gpio.hex expect cause 9 and halted=1 |
   | 63:32 | fault_pc = 0x14 for gpio.hex |
   | 95:64 | fault_addr = 0 for EBREAK. Use H2T §3.1 for other halts |
   | 127:96 | Last trap mcause, bit 31 interrupt, remaining bits code. Check STATUS[3] trap_seen before interpreting zero |

7. **CPU and traps (DIV in Images and WB, extensions not simulated here).**
   Start in M-mode with mfvhalt bit 0 set. div.hex computes
   signed 12 / 3 and writes GPIO. Require 4 and EBREAK at PC 0x14, address
   zero. For extended tests use target-linked RV32IM_Zicsr vectors with known
   signatures for ALU, branches, SRAM stores/loads, multiply, divide/remainder
   and CSR reads (misa 0x40901100). Initialize DMEM and scratch before use.
   Compare every returned signature against its reference. Include an illegal
   instruction in a separate image and require halted=1, cause 1, offending
   PC and address zero. running may remain high.

   For trap tests install a word-aligned direct mtvec handler before clearing
   CSR 0x7C0 bit 0. Park in the handler for capture. M-mode ECALL must give
   halted=0, mirrored cause 8 and trap_cause=11. Check mepc and mtval against
   the mirrored PC and address. Separately set mtimecmp ahead before enabling
   MTIE and global MIE. On timer expiry require 0x80000007, mirrored cause
   and address zero. Reset between tests.

8. **AI instructions and sequencer (DOT4 and EPOCH in Images and WB,
   extensions and inference not simulated here).** dot4.hex dots four signed −1 lanes
   with themselves. Require GPIO=4, EBREAK PC 0x10 and address zero. Extend
   to all 12 custom-0 operations from the datasheet with signed extremes,
   accumulator dependencies, rounding ties and saturation. Compare full words
   against the [numeric contract](../spec/numeric_contract.md) and reference
   vectors. A nibble match alone only passes the smoke test.

   epoch.hex writes EPOCH to 0x20001400 with empty reset configuration,
   polls 0x20001800 until busy clears, emits status low byte on TX and low
   nibble on GPIO, then halts. Require byte 0x01, GPIO=1 and EBREAK PC 0x24.
   This checks command and status, leaving computation for the next test.

   Prepare a fitting known-answer workload using [ABI §§3–5](../spec/abi_v1.md).
   IMEM is 16 KiB, DMEM 16 KiB and scratch 4 KiB. Preload DMEM in WB hold
   or use startup stores, paced UART or the step 5C stream with a matching
   firmware consumer. Configure rings and entries while idle, EPOCH, populate
   ring slots, INPUT, RUN convolution then dense layers, RELEASE as required.
   Bound each wait externally. Require status bits [2:0]=001 after completion,
   expected job counts and exact UART logits and class for cold and warm hops
   against the frozen oracle. Repeat after EPOCH to detect stale state.
   H2 assisted **SIM** 24/24 words and FPGA **BOARD_MEASURED** 13,312/13,312
   classes are separate historical tests, with no silicon throughput guarantee.

9. **Bench scan (not simulated in these receipts).** Check the built variant.
   H2C scan insertion and flush are separate from the routed design. Require
   approved access and chain lengths before testing. For a separate H2D
   build only, with approved H2D scan ports, timing and current budget, reset,
   select shift, flush zeros then distinct marker patterns, compare serial
   delays and chain identity, disable scan and repeat functional checks.
   Require eight unique matches, seven × 912 and one × 908 cells, total 7292
   excluding SRAM (**SYNTH**, flush **SIM**, datasheet DFT). Use approved
   capture vectors only where available. Shift rate, capture limits and
   silicon coverage are to be measured.

10. **Current and shmoo (not simulated).** Record baseline current from power-on onward.
    At the approved reference point measure each rail at reset, clocked idle,
    boot and repeated inference. Trigger on workload markers and record load
    voltage, average and peak current, temperature, bandwidth and integration
    window. Separate management and regulator losses or label combined readings.
    Pass only within owner-approved limits with no droop outside the approved
    band. H2 **ROUTED** at TT 25 MHz was 40.59 mW idle and 42.18 mW active.
    Neither gives a trip limit or transient peak.

    Use fv_shmoo.sweep on an approved grid only. Hold reset during transitions,
    verify rails and clock before release, retune UART per point, keep WB fixed
    during execution and rerun boot, echo, CPU and AI checks. Require every
    expected result within the approved observation window for PASS. Save FAIL
    for a reproducible functional mismatch or timeout with valid stimulus.
    Abort on unsafe readings or unreliable instrumentation. Repeat boundary
    points and return to baseline. Report holes and all failed attempts.
    H2 **ROUTED** analysis used 40 ns TT/FF and 48 ns SS with fill allowance.
    SS raw max RC setup failed at 40 ns (−1.9986 ns). Slowing cannot fix hold.
    H2C operating range and maximum frequency are to be measured.

Archive the grid, traces, readings and failures with board/die IDs, calibration,
approved limits, firmware and input hashes, source commit, dirty state, commands
and UTC in the project's evidence run structure with meta.json. Accept only the
tested configuration when all applicable gates pass. Keep blocked work explicit.

## Failure diagnosis

| Symptom | Likely cause | Next probe |
|---|---|---|
| Current limit or hot spot | Bridge, reversed part, driven unpowered pad | Shut down, disconnect drivers, repeat rail resistance and inspection |
| No ready or all pads floating | Management flash, reset or mux | Check WB clock/reset, management GPIO and configuration load |
| No running and no error | Missing sync, stopped clock, crossed wires | Scope 8 against WB and decode first four bytes |
| UART boot_error high | Baud, framing, word count, timeout, CRC or write rejection | Compare capture to dry-run bytes and gaps, retry full K |
| Wrong ID or WB error | User interface, decode, width, owner or queue state | Stop on ID mismatch. Otherwise capture CTRL, STATUS, LEVEL and LOAD_ADDR before W1C |
| Missing stream results | Output overflow or stalled consumer | Save STATUS and LEVEL without popping, check DMEM increment and drain rate, discard overflowed run |
| running high, no K | Wrong payload, TX mux, CPU halt | Probe 9 directly and decode stable LA against the image |
| K works, echo fails | Wrong top, stale byte, overrun | Verify H2T build, inspect status bits 2–3 and pop store |
| GPIO skew or LA changes | Asynchronous inputs, torn reads, management driving | Hold inputs before boot, verify LA direction and repeat parked reads |
| Unexpected halt or repeated trap | Wrong ISA, handler or interrupt setup | Decode both cause fields, inspect instruction at PC and mtvec |
| EPOCH works, inference stalls or differs | Empty stream, uninitialized data, stale rings | Inspect job count, status cause [6:4], engine cause [10:8] and first divergent buffer |
| Marginal grid failures | UART mismatch, droop or timing | Verify bit period and load voltage under activity, repeat baseline and compare failures |
