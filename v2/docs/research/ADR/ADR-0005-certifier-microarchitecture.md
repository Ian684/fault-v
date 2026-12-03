# ADR-0005: Certifier microarchitecture, parallel vs serial lanes (OPEN)
- Date: 2026-12-03 · Status: PROPOSED (next experiment) · Reviewer: pending
- Evidence: parallel 12-lane `fv2_margin_cert` (WL=32): Vivado 2022.2 OOC xc7z020 placed+routed: 2,749 LUT (5.17%), 401 FF, 0 DSP, 0 BRAM, WNS +4.884 ns at 10 ns. RTL vs golden: 612 sequences / 9,619 steps / 0 errors; 6/6 mutants detected.
- Observation: each hidden unit needs 512 MACs (~128 DOT4 beats at best), so a serial 1-lane certifier (12 cycles/step) hides under the MAC time; |L| <= 516,233 for the pilot model -> WL=21 suffices.
- Proposal: compare serial WL=21 vs parallel WL=32 on LUT/FF/fmax and on L2 cycles in the integrated sim; choose by Pareto.
