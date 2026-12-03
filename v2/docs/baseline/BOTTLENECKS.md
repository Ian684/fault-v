# Fault-V 1.0 architecture reading and per-module bottleneck hypotheses (G0, RTL reading only)

Source: baseline commit 78ac5da. Files: `final/design/rtl/*.sv` (ASIC) and `demo/fault-v-cnn-demo-v1.0/cnn_build/rtl/*.sv` (FPGA). Everything below comes from **reading the code**. The cycle counts are hypotheses that G2 will measure with counters; they are not measured values.

## FPGA build tree vs ASIC build tree

The two trees share the core logic: `control_fsm`, `fault_v_cpu`, `decoder`, `fault_v_accelerator`, `fault_v_dma`, `fault_v_job_regs`, `fault_v_pkg` and the stream package are byte-identical. The differences are:
- `fault_v_memory`: the FPGA uses an inferred `ram_style="block"` array; the ASIC uses 2 KiB `sky130_sram_2kbyte_1rw1r_32x512_8` macro banks (142-line diff).
- `fault_v_soc`: 28-line diff in the glue logic.
- `fault_v_io`: GPIO input is 4 bits on the FPGA and 2 bits on the ASIC.
- Synthesis attributes only: `custom_exec` and `fault_v_dot_pipeline` carry `keep_hierarchy`/`use_dsp`.
- `fault_v_mem_arbiter`: a block was split in two, functionally the same on reading.
- `uart_tx`: a width cast.
- ASIC-only modules: `fault_v_asic_top`, `fault_v_loader`, `fault_v_uart_rx`.

Consequence: FPGA cycle counts carry over to the ASIC only if the memory response timing matches. Both trees use `RESPONSE_DELAY` = 1, but the ASIC adds a `read_pending` cycle because OpenRAM output is valid after the falling edge. G2 must measure both trees.

## Memory map (data side, from `fault_v_soc.sv`)

IMEM is 0x0000_0000–0x3FFF (16 KiB) and is reachable only by the boot loader and the fetch port. DMEM is 0x1000_0000–0x3FFF (16 KiB) and the scratchpad is 0x1001_0000–0x0FFF (4 KiB); both are on the data bus. MMIO sits at 0x2000_0xxx (status, IO, DMA, accelerator). Model data must therefore fit in **20 KiB** (DMEM plus scratchpad).

## Per-module hypotheses

| Module | What the RTL does | Bottleneck hypothesis (to measure in G2) |
|---|---|---|
| `control_fsm` / `fault_v_cpu` (C0) | Multicycle FSM: FETCH → DECODE → EXEC → WB; loads go through MEM_CHECK → LOAD_WAIT → LOAD_WB; custom ops go through CUSTOM_START → WAIT → COMMIT (→ ACC_READ). | CPI ≥ 4 for ALU instructions, more for loads and custom ops. The scalar control overhead on the critical path (descriptor setup, loops, bound bookkeeping) is significant at small kernels. |
| `custom_exec` | 4× mul16. DOT4/DOT4SU/DOT4ACC take 1 EXEC + 1 RESPONSE cycle; DOT8 (INT4) takes 2 beats for 8 products; RQNT8 takes 3 cycles (exact INT32×INT16, round half away from zero by magnitude). | INT4 DOT8 yields **the same products per beat as INT8 DOT4**, so INT4 saves bytes but not MAC cycles. This is why H-P was not supported in the pilot. |
| `fault_v_accelerator` (A0) | Per 4-MAC group: A_REQ → A_WAIT → B_REQ → B_WAIT → PUSH. The 3-stage `fault_v_dot_pipeline` sits behind it. `count ≤ 1024` groups; INT32 accumulator. | At least 5 FSM cycles per group plus 2 memory service times, so roughly 0.4–0.8 MAC/cycle against a 4 MAC/cycle datapath. The pipeline is mostly idle. Overflow cannot happen: 1024·4·128·128 = 67 M < 2³¹. |
| `fault_v_dma` | Per word: READ_REQ → READ_WAIT → WRITE_REQ → WRITE_WAIT. | At least 4 cycles per word plus memory latency; no burst, no FIFO. |
| `fault_v_mem_arbiter` | 3 masters, round-robin, **one outstanding transaction globally**; ownership is held until the response. | CPU, DMA and accelerator are fully serialized. The arbiter cannot exceed one access per (latency + 1) cycles. |
| `fault_v_memory` (ASIC) | 18 × 2 KiB 1rw1r macros. Only **port 0** is used; **port 1 (read-only) is tied off**. `req_ready` is low while busy or while a response is pending. | One access per ~2–3 cycles, and the bank parallelism is unused. Wiring the idle read port and allowing bank-parallel access is an H-A lever that needs no new macros, which keeps it in the same 36 KiB / same macro count budget. |

## Implications for the 2.0 direction

1. The pilot op counts ignore these supply limits. Measured L2 on Fault-V 1.0 would be dominated by memory service and FSM overhead, which hides some of the MAC savings that reuse and certification give. This is why spec §4.2 requires that G2 runs before conclusions are drawn.
2. The bound engine's per-step work (12 pair updates) is small next to one hidden unit (512 MACs ≈ 128 group transactions on A0). A serial certifier is enough (ADR-0005).
3. The second SRAM read port gives a 2× read bandwidth candidate (M2) at zero macro cost. It needs H2 timing and power evaluation.
