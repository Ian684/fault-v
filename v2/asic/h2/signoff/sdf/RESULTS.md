# P1 SDF gate-level simulation of the signed-off H2 so2 netlist (2026-12-17)

Evidence class: SIM (gate level, back-annotated from ROUTED parasitics). The stimulus and checking are the so2 power
GLS (`power/gls/tb_gls.sv`): 128 streamed input samples, 24 output words compared with the RTL expectation, plus a check
that the chip boots and never halts.

## Flow

1. `write_sdf_h2.tcl` / `run_sdf_h2.sh`: OpenROAD writes one SDF per corner from the so2 ODB and SPEF
   (tt_nom, ff_min, ss_max).
2. `run_sdf_gls.py <corner> <period_ns>`: compiles the sky130_fd_sc_hd timing models, the SRAM model and the so2 netlist
   in xsim 2022.2, back-annotates the SDF (`-sdfmax`, or `-sdfmin` for FF), runs `tb_sdf.sv` and records
   timing-check violations, output words and X on outputs in `meta.json`.

Two adjustments, both recorded in every receipt's `meta.json` (`sdf` block):

- The 18 SRAM `CELL` blocks are dropped. The OpenRAM simulation model has no specify block, so xsim rejects the whole
  file (XSIM 43-3462). The SRAM delays come from the model's own constants (DELAY 3 ns). The SRAM pin timing is
  therefore **not** back-annotated; STA covers it.
- **SDF values are multiplied by 1000.** Measured with one-buffer tests: xsim 2022.2 applies every SDF value 1000×
  too small (IOPATH 3.3 ns behaved as 3.3 ps, both under `(TIMESCALE 1ns)` and under `(TIMESCALE 1ps)` with 3300),
  while still reporting the annotation as successful. With the values ×1000 under `(TIMESCALE 1ns)`, the delays land
  exactly (3.300 ns and 0.727 ns). Check on the real netlist: at SS the SRAM clock pin now switches 4.5 ns after the
  testbench clock (before: 1–2 ps).

## Results (fixed flow)

| Corner | Period | STA setup / hold slack (ns) | GLS | Receipt |
|---|---:|---|---|---|
| TT 25 °C 1.80 V | 40 ns | +8.69 / +0.15 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_tt_nom_40ns_20261217T125547Z_9a7321 |
| FF −40 °C 1.95 V | 40 ns | +12.82 / +0.014 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_ff_min_40ns_20261217T131231Z_f0eafb |
| SS 100 °C 1.60 V | 45 ns | +0.50 / +0.55 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_ss_max_45ns_20261217T123718Z_fd813b |
| SS 100 °C 1.60 V | 40 ns | −2.00 / — | FAIL as expected: 4 `$setuphold` violations from 24.7 ns, no output words (timeout) | p1_sdf_gls_ss_max_40ns_20261217T132838Z_477280 |

The SS 40 ns failure is the positive control: the back-annotated simulation detects the setup violation that STA
reports. The SS 45 ns run carries the diagnostic SRAM pin trace (`SDF_PROBE=1`, `meta.probe = true`); the trace only
prints and does not change the stimulus.

## Superseded runs (kept, do not count)

- TT 40 PASS (p1_sdf_gls_tt_nom_40ns_20261217T112644Z_af6fde) and FF 40 PASS
  (p1_sdf_gls_ff_min_40ns_20261217T114037Z_debb17) ran with the 1000× too-small delays, i.e. almost zero delay.
- SS 40 / SS 45 (…115832Z_1dc3a5, …120116Z_d2d78b) and the probe runs …1226*, …1228*, …1230* failed (…122616Z_9989e1 was cut short by my shell pipe and has no logs) at boot with X on
  debug_status under the same unscaled delays.
- Six incomplete TT runs (…1111*–…1124*) are earlier setup attempts (SRAM annotation error, testbench fixes).

## Limits

- One workload (so2 stream, 24 words). It is not a coverage claim; STA remains the timing sign-off.
- SRAM timing is not back-annotated (see above).
- Setup, hold and width limits come from the SDF TIMINGCHECK entries (scaled like the delays); the cell models' own
  limits are zero. Hold is exercised at FF only.
