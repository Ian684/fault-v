# H2C management Wishbone

This is the register map in the signed layout so3/ws3 (ADR-0039).

The wrapper connects the Caravel slave directly to fault_v_h2c_top. Its
fault_v_h2c_wb module lives in the same file to keep the existing compile
lists and UART runners usable. Unconnected bench inputs default to idle.

## Bus contract

The bridge, loader, SoC and SRAM all use wb_clk_i. No user_clock2 path
or asynchronous FIFO is involved. wb_rst_i asserts the top reset pipe
asynchronously. Allow three rising edges for release before the first
request. While system_reset is high ACK is suppressed.

Classic cycles only. Hold CYC, STB, address, WE, SEL and write data stable
through the rising edge sampling ACK. The first active rising edge commits
the operation and registers ACK and read data. The master samples ACK on
the second edge. This bound includes illegal requests. A continuously
asserted request starts another transfer on the third edge. No retry or
abort after acceptance. Decode the full byte address, base `0x3000_0000`,
aligned 32-bit words, SEL = 0xf. All writes return zero. Invalid reads
return zero. Invalid transfers set STATUS.error and have no other bus
side effect. These include wrong directions, bad addresses, partial words,
reserved write bits and failed preconditions below.

| Offset | Register | Access | Fields |
|---|---|---|---|
| 0x00 | CTRL | RW | 0 WB owner, 1 WB run, 2 soft reset pulse (reads zero) |
| 0x04 | STATUS | R / W1C | 0 running, 1 boot_error, 2 halted, 3 trap_seen, 4 error, 5 output overflow, 6 seq_busy |
| 0x08 | LOAD_ADDR | RW | Next SoC byte address |
| 0x0c | LOAD_DATA | W | Full word, increment address by four on acceptance |
| 0x10 | STREAM_IN | W | Enqueue one input word |
| 0x14 | STREAM_OUT | R | Pop oldest result |
| 0x18 | LEVEL | R | Bit 0 input holding register occupied, bits 10:8 output count (0–4) |
| 0x1c | ID | R | 0x46563201 (FV2, revision 1) |

Only STATUS bits 4 and 5 accept write-one-to-clear. A new overflow wins
over clearing. Bus error persists until W1C or hardware reset. boot_error
reports the UART loader and reads zero in WB mode.

## Boot and restart

* Hardware reset selects UART (CTRL = 0). Keep pad 8 idle high during WB
  bring-up. No new strap is assumed. A UART frame can start the core before
  management claims ownership. Decided (ADR-0036): no strap; pull-up on pad 8,
  no host during WB bring-up, management writes CTRL = 1 first.
* Read ID, clear stale flags with STATUS = 0x30, write CTRL = 1 (WB hold).
  The registered owner selects exactly one boot bus. The previous owner
  can finish a write on the selection edge. WB holds the loader in reset,
  discarding partial UART state. CTRL = 0 returns to UART, which needs a new
  frame after WB. Writing 0 while already in UART leaves its state alone.
* Only WB hold permits writes to LOAD_ADDR and LOAD_DATA. Start at 0 for
  IMEM, then set LOAD_ADDR to 0x10000000 for DMEM. Each region is 16 KiB,
  last aligned offset 0x3ffc. Scratch is excluded. Write words in address
  order (lowest byte in bits 7:0). No CRC, readback or implicit zero fill.
  Initialize all needed words. The pinned memories assert boot_ready
  independently of valid when idle and addressed. A refused word or a
  write past the end sets error without advancing or wrapping. Check
  STATUS before release and reload on failure.
* Write CTRL = 3 from WB mode to release reset at PC zero. As for UART,
  core_reset = system_reset || !running. A halt leaves running high.
  CTRL = 1 holds the core in reset again. CTRL = 5 resets into WB hold,
  CTRL = 4 resets into UART sync. Soft reset and owner changes reset the
  load address to zero and preserve SRAM. All other CTRL encodings are
  illegal, including direct UART-to-run. Pad 8 still feeds firmware RX.

## Streaming in either boot mode

Use a single management producer and consumer. After running goes high,
poll LEVEL bit 0 clear before each input write. The one-word queue holds
sin_data and sin_valid stable until sin_ready and permits same-edge
replacement. LEVEL excludes the SoC's own 64 entries. A full queue with
no drain or a write while held sets error and discards the write. This
avoids an unbounded wait when firmware stops consuming.

Poll LEVEL[10:8] nonzero before reading STREAM_OUT. Empty reads set error.
The four-word FIFO takes every sout_valid pulse, including during a pop.
A full FIFO without a pop drops the newest result and sets overflow.
Drain often enough for the program's burst rate and check overflow before
trusting a result set. Holding the core in reset flushes both queues and
overflow. A halt alone preserves them. The CPU still uses ABI v1 §4
at 0x20002000 with unchanged word and byte order.

## RTL regression

Run `..\venv\Scripts\python.exe -B v2/asic/h2c/tests/run_wb.py` from the
repo root. This targets the SystemVerilog top including the bridge, avoiding
the previous xvlog issue with the Verilog wrapper's default_nettype none.
It reuses the UART echo bench with WB idle. The wrapper, actual management
address delivery, pad mux, clock timing and powered harness remain full-chip
checks. SIM receipts go under v2/evidence/runs/p5_h2c_wb_*.
