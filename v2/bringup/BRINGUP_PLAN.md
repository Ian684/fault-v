# H2C first-silicon bench sequence

Use the [owner gates and commands](README.md) before any session. Record pass,
fail, blocked or inapplicable per step. Stop at the first unexpected result,
save traces and diagnose before advancing. On unsafe power, heat or contention,
isolate drivers and shut down using the approved sequence immediately.

The [datasheet](../docs/datasheet/H2_DATASHEET.md) and [limits](../docs/datasheet/LIMITS.md)
describe H2 so2. Its routed timing and power are comparison points only. For
H2C the [wrapper](../asic/h2c/rtl/user_project_wrapper.v),
[core top](../asic/h2c/rtl/fault_v_h2c_top.sv) and
[H2T v0.3.4](../spec/h2t_arch.md) govern RX, ISA and traps. All functional
expectations below are **THEORETICAL** RTL definitions or derived test vectors
unless explicitly tagged. All physical results and unspecified tolerances,
timeouts and limits are **to be measured**. A missing safety limit blocks power.

## Ordered gates

1. **Unpowered inspection and continuity.** Confirm die variant, orientation,
   board revision, BOM, solder joints, decoupling, connectors, jumpers and
   [DRAFT pad assignments](../asic/h2c/pinmap.csv) against the released schematic.
   With cables and supplies isolated, check each rail to ground and adjacent
   rails for shorts, then continuity to supply pins, returns and each accessible
   signal. Record settled resistance and compare with the approved board reference.
   Pass only with all expected paths present and no unexplained bridges or opens.
   Resistance limits are to be measured.

2. **Power with reset asserted.** Obtain the board and shuttle rail order,
   allowed ramps, pad levels, per-rail current limits and shutdown order first.
   These are to be measured and approved by the owner. Keep probes high impedance
   and external drivers disconnected. Establish common ground, preset limits
   with outputs off, assert wb_rst_i and enable rails individually in approved
   order. Check voltage at load, inrush and settled current before each next
   enable. Verify harness isolation before management reads or driving across
   power domains. Pass only with all rails in their approved bands, no limiting,
   back-power or abnormal heating. H2 TT **ROUTED** uses 1.80 V at 25 °C.
   This supplies no H2C ramp, pad rating or current limit.

3. **Clock and reset.** Check continuous wb_clk_i at the approved start point
   through stabilization and reset, with RX idle high once powered. user_clock2
   is unused. Verify frequency, duty and integrity against board limits before
   releasing active-high wb_rst_i. Per [CDC](../asic/h2c/cdc.md), internal reset
   releases after three rising edges, wrapper outputs after four. Expect user
   drivers disabled and LA clamped to zero until active. Check accessible
   signals with the mux state recorded. Do not infer internal edge timing from
   management startup delay. Pass on stable clock, clean release and no early
   drive. Recheck after every reset.

4. **Management handoff.** Boot management flash using
   [h2c_boot.c](../asic/h2c/tests/h2c_boot/h2c_boot.c) as the external-host
   scaffold. Preserve startup pads 0–4. Remove the 6→8 jumper for host TX.
   Select user input pull-up on 8, pull-downs on 10–11, user outputs on 9
   and 12–17. Call GPIOs_loadConfigs(), then User_enableIF(), then signal
   management GPIO ready high. Extend management firmware for LA reads with
   la_oenb all ones and input sampling enabled. Pass when ready, 8 and 9 high,
   16 (running) and 17 (boot_error) low, with only one TX source. Wait at
   least two idle bit periods as in the harness scaffold. Wishbone returns
   zero and discards writes. LA cannot start boot.

5. **Loader negative control and minimal execution.** Capture pads 8, 9, 16,
   17 before sending. Use idle-high 8N1 LSB first, 217 WB clocks per bit
   (nominal 115200 baud at 25 MHz per H2C README). Verify actual bit time.
   Keep gaps below 25,000,000 clocks during a frame. The
   [loader](../rtl/v1_zmmul_p/fault_v_loader.sv) expects 46 56 01 00, LE16
   count of 1–4096 words, LE32 payload from IMEM zero, LE32 reflected CRC32
   over payload only (0xEDB88320, initial and final XOR 0xFFFFFFFF).
   Send k.hex with --bad-crc. Require error=1, running=0 and TX idle.
   Resend the entire good frame without reset. Require error=0, running=1
   and one K (0x4B) from firmware after the remaining 4092 words are cleared.
   There is no loader ACK. Writes precede CRC validation. Reset and repeat
   handoff before every new image once running, even after a halt.

6. **Firmware RX, GPIO and LA.** Boot echo.hex. After running, send 0x5A,
   wait for 0x5B, then send 0xC3 and require 0xC4. These pairs passed
   [core-top RTL SIM](../evidence/runs/p5_h2c_echo_20261218T053550Z_38c010/verdict.txt).
   Pad 8 now feeds firmware. Poll 0x20000104 bit 2, read 0x20000108,
   write a full word there to pop, then transmit byte plus one modulo 256
   at 0x20000100. The holding register is one byte. Bit 3 means overrun
   and clears on pop. Require running high, error low and no halt.

   For gpio.hex set pads [11:10] before execution and hold through halt.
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
   | 127:96 | Last trap mcause, bit 31 interrupt, remaining bits code. trap_seen is absent from LA. A zero word is ambiguous |

7. **CPU and traps.** Start in M-mode with mfvhalt bit 0 set. div.hex computes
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

8. **AI instructions and sequencer.** dot4.hex dots four signed −1 lanes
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
   IMEM is 16 KiB, DMEM 16 KiB and scratch 4 KiB. Use startup stores or
   paced firmware UART transfers for data and weights. External stream input
   is tied idle. Configure rings and entries while idle, EPOCH, populate
   ring slots, INPUT, RUN convolution then dense layers, RELEASE as required.
   Bound each wait externally. Require status bits [2:0]=001 after completion,
   expected job counts and exact UART logits and class for cold and warm hops
   against the frozen oracle. Repeat after EPOCH to detect stale state.
   H2 assisted **SIM** 24/24 words and FPGA **BOARD_MEASURED** 13,312/13,312
   classes are separate historical tests, with no silicon throughput guarantee.

9. **Scan only if a separate H2D variant was built.** Mark inapplicable on
   this H2C. With approved H2D scan ports, timing and current budget, reset,
   select shift, flush zeros then distinct marker patterns, compare serial
   delays and chain identity, disable scan and repeat functional checks.
   Require eight unique matches, seven × 912 and one × 908 cells, total 7292
   excluding SRAM (**SYNTH**, flush **SIM**, datasheet DFT). Use approved
   capture vectors only where available. Shift rate, capture limits and
   silicon coverage are to be measured.

10. **Current and shmoo.** Record baseline current from power-on onward.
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
| Error high | Baud, framing, word count, timeout, CRC or write rejection | Compare capture to dry-run bytes and gaps, retry full K |
| running high, no K | Wrong payload, TX mux, CPU halt | Probe 9 directly and decode stable LA against the image |
| K works, echo fails | Wrong top, stale byte, overrun | Verify H2T build, inspect status bits 2–3 and pop store |
| GPIO skew or LA changes | Asynchronous inputs, torn reads, management driving | Hold inputs before boot, verify LA direction and repeat parked reads |
| Unexpected halt or repeated trap | Wrong ISA, handler or interrupt setup | Decode both cause fields, inspect instruction at PC and mtvec |
| EPOCH works, inference stalls or differs | Empty stream, uninitialized data, stale rings | Inspect job count, status cause [6:4], engine cause [10:8] and first divergent buffer |
| Marginal grid failures | UART mismatch, droop or timing | Verify bit period and load voltage under activity, repeat baseline and compare failures |
