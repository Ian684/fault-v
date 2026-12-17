# R08: stretch goals, tracked (2026-12-17)

The pass condition asks that every stretch item is tracked and its gap stated. It does not ask that every item is met.

| Stretch item | Status | Best evidence | Gap |
|---|---|---|---|
| Credible energy | **Partly met: tool estimate** | E45: 35.3 µJ per kws10 hop (C08) at 25 MHz TT. Power is 42.2 mW from a gate-level SAIF on the signed-off H2 layout (ROUTED + SIM); IR/EM were rerun with that activity. R06: 10.6× less energy per inference than H1 at the same capacity. | No silicon and no board power measurement (the PYNQ-Z2 has no per-rail current sense in this setup). The SRAM liberty power is per clock. Only one hop and the TT corner were measured. |
| 100 MHz | **Not met** | FPGA K4: 75 MHz met, 100 MHz not (G8 E37, BOARD_MEASURED at 75 MHz). ASIC H2: 40 MHz met, 50 MHz not (E45, ROUTED TT). | The critical paths are half-cycle paths in the 1.0-derived CPU and the region lock. Closing them needs RTL retiming, which is planned for H2T, not H2. |
| 100k windows | **Met (SIM)** | G10 frozen run: 251,734 windows in 1,356 OK records, every one exact against the oracle. Board: 3 × 13,312 hops exact (B10/B7/B6, G10 §5.5), independently recomputed by the ecosystem. | The board subset is about 40k, not 100k. |
| More datasets | **Met** | Three domains: Speech Commands kws10 (primary), Paderborn pu3 (secondary, CC BY-NC), CWRU fault9 (pilot). | Paderborn and CWRU have fewer than 30 units, so they are `limited` and count toward no G10 verdict. |
| More cores | **Met** | PicoRV32 (B4) and CV32E40P with and without XPULP (B5/B5P): cycles, own-clock time (G10 §5.2) and equal-area synthesis (E49). | External cores are core-only OOC on FPGA and synthesis-only in sky130. None was placed and routed in sky130. |

Summary: three of five items are met, one is partly met, and 100 MHz is not met. Nothing here changes a registered verdict.
