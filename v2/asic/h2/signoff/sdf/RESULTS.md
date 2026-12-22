# P1 SDF gate-level simulation of the signed-off H2 so2 netlist (2026-12-17, repeated 2026-12-23)

Evidence class: SIM (gate level, back-annotated from ROUTED parasitics). The stimulus and checking are the so2 power
GLS (`power/gls/tb_gls.sv`): 128 streamed input samples, 24 output words compared with the RTL expectation, plus a check
that the chip boots and never halts.

## Flow

1. `write_sdf_h2.tcl` / `run_sdf_h2.sh`: OpenROAD writes one SDF per corner from the so2 ODB and SPEF
   (tt_nom, ff_min, ss_max).
2. `run_sdf_gls.py <corner> <period_ns>`: compiles the sky130_fd_sc_hd timing models, the SRAM model and the so2 netlist
   in xsim 2022.2, back-annotates the SDF (`-sdfmax`, or `-sdfmin` for FF), runs `tb_sdf.sv` and records
   timing-check violations, output words and X on outputs in `meta.json`.

Four adjustments, the first three recorded in every receipt's `meta.json` (`sdf` block):

- The 18 SRAM `CELL` blocks are dropped. The OpenRAM simulation model has no specify block, so xsim rejects the whole
  file (XSIM 43-3462). The SRAM delays come from the model's own constants (DELAY 3 ns). The SRAM pin timing is
  therefore **not** back-annotated; STA covers it.
- **SDF values are multiplied by 1000.** Measured with one-buffer tests: xsim 2022.2 applies every SDF value 1000×
  too small (IOPATH 3.3 ns behaved as 3.3 ps, both under `(TIMESCALE 1ns)` and under `(TIMESCALE 1ps)` with 3300),
  while still reporting the annotation as successful. With the values ×1000 under `(TIMESCALE 1ns)`, the delays land
  exactly (3.300 ns and 0.727 ns). Check on the real netlist: at SS the SRAM clock pin now switches 4.5 ns after the
  testbench clock (before: 1–2 ps).

- **Wire delays move into the receiving cells (2026-12-23).** xsim 2022.2 ignores `INTERCONNECT` entries and reports nothing. A
  delay probe on H2C showed it: from net to net over a clock buffer only the cell delay was there. `wire_delays.py` adds every wire
  delay to the paths from that pin and corrects setup, hold, recovery and removal by data wire minus clock wire. Every run now
  measures the three clock buffers with the longest input wire. The values must equal the SDF file within 2 ps, else the run does
  not count.
- The clock starts 100 ns after time 0. Before, its first edge came while the start values still moved through the logic.

## Results (2026-12-23)

| Corner | Period | STA setup / hold slack (ns) | GLS | Receipt |
|---|---:|---|---|---|
| TT 25 °C 1.80 V | 40 ns | +8.69 / +0.15 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_tt_nom_40ns_20261222T190223Z_a6afb5 |
| FF −40 °C 1.95 V | 40 ns | +12.82 / +0.014 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_ff_min_40ns_20261222T190132Z_bb43d8 |
| SS 100 °C 1.60 V | 45 ns | +0.50 / +0.55 | PASS: 24/24 words, 0 timing violations | p1_sdf_gls_ss_max_45ns_20261222T185823Z_8c430a |
| SS 100 °C 1.60 V | 40 ns | −2.00 / +0.55 | FAIL as expected: no output word until the timeout, 0 timing violations | p1_sdf_gls_ss_max_40ns_20261222T185943Z_1d7e2c |
| SS 100 °C 1.60 V | 20 ns | not run | FAIL as expected: the boot check fails at cycle 22, 0 timing violations | p1_sdf_gls_ss_max_20ns_20261222T185703Z_711a5b |

Control: netlist, SDF file and bench are the same at 45 ns and 40 ns. Only the period differs, and at 40 ns the chip gives no output,
as the setup slack of −2.00 ns predicts. No violation is reported there. A setup check sees a change only inside its window; data that
comes after the clock edge is not reported, and the flop keeps the old value. The SRAM model has no checks at all. A run is therefore
a PASS only if every word is right and no violation is reported.

## Superseded runs (kept, do not count)

- The four runs of the first version of this table had cell delays but **no wire delays**: TT 40 (…125547Z_9a7321), FF 40
  (…131231Z_f0eafb), SS 45 (…123718Z_fd813b), SS 40 (…132838Z_477280). The 4 violations of that SS 40 run were called a positive
  control. That was wrong: they came at 24.7 ns, the first clock edge, before the start values had settled.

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
