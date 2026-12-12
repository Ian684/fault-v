# Roofline and bytes per MAC of the 2.0 SoC (E13, 2026-12-12)

Every number here is a measurement already on record; nothing is assumed except the port width (32 bits), which is a property of the SRAM macro.
Sources:
- `ADR-0015` (feed, engine-level SIM);
- `G04_REPORT.md` §4 (E23, real feed);
- `G10_REPORT.md` and `evidence/g10/summary.json` (SoC SIM, frozen test run).

## 1. The two roofs

| Quantity | Value | Source |
|---|---|---|
| Compute peak | 4 MAC/cycle (DOT4, INT8) | engine RTL; utilization is defined against it in ADR-0015 and ADR-0024 R04 |
| Operand ports | 2 read ports × 32 bit = **8 B/cycle** (port 0: stream A = weights; port 1: stream B = activations) | 1rw1r macro; M2 feed, ADR-0015 |
| Machine balance | 4 MAC / 8 B = **0.5 MAC/B** | — |
| Dot-product operand intensity without operand reuse | 4 B A + 4 B B per 4 MAC = 0.5 MAC/B | — |

The dot stream therefore sits exactly at the ridge point. Peak needs both ports to deliver on every cycle; any extra byte (bias, write-back, descriptor fill) makes the stream memory-bound.

## 2. Measured points

| Point | bytes/MAC | Bandwidth bound (8 B/cycle ÷ bytes/MAC) | Measured | Gap to bound |
|---|---|---|---|---|
| A0 (1.0 accelerator), one port, one outstanding transaction | — | — | 7.01 cycles per 4 MAC = 0.57 MAC/cycle (14%) | not bandwidth: FSM/latency bound (A_REQ→A_WAIT→B_REQ→B_WAIT→PUSH) |
| M1 (single port, decoupled) | — | 4 B/cycle → 2 MAC/cycle | 48–50% | at the single-port roof |
| M2 (dual port), engine testbench | — | 4 MAC/cycle | 98–99% (adverse layouts 66–75%) | at the roof |
| D1 engine, speech hop 256, real feed (E23) | 2.07 | 3.86 MAC/cycle (96.6%) | 91.7% | 5% (descriptor fill/drain and bias cycles) |
| D1 engine, fault9 GAP, real feed (E23) | 2.22 | 3.60 MAC/cycle (90.1%) | 73.7% | small-G layers (conv1 G = 2: 47%) |
| **B10 SoC, primary cell (G10, 30 speakers)** | — | — | 52,384 MAC in a median L0 of 14,574 engine-busy cycles = **3.59 MAC/cycle (89.9%)** | — |

## 3. Where the SoC time goes (B10, primary cell, median per hop)

- L2 = 17,982 cycles. Of these, the engine is busy for L0 = 14,574 cycles (81%). The other 19% are CPU commands, data preparation and moves, and the head.
- With the engine at 89.9% of peak and busy for 81% of L2, the hop runs at 2.91 MAC/cycle, or 73% of the 4 MAC/cycle peak over the whole hop.
- B7 (same engine, state kept by firmware) needs 19,556 cycles. The hardware state engine removes 1,574 cycles per hop (8%) on this cell. This is consistent with R03's 1.096× (a median of per-speaker ratios): the engine is already close to its roof in both configurations.

## 4. What this means

- The memory feed works: from A0 to B10, utilization rises from 14% to 89.9% on real workloads, inside the same 1rw1r macros. This is the measured half of H-A (R04 utilization).
- It costs logic. Routed on the same FPGA, the engine `u_eng` uses 1,766 LUT where A0 used 1,288 LUT. R04's equal-resource Pareto part is therefore NOT_SUPPORTED (G10_REPORT §5.1).
- More throughput per hop would need operand reuse inside the engine, which would raise MAC/B above 0.5. Of the G4 candidates only D2 (4-lane broadcast) does: it reuses B across lanes and reaches 1.32 B/MAC (0.76 MAC/B). D2 was not chosen, because it needs a 4-bank interleaved weight memory and 3.2× D1's LUTs (ADR-0019).
