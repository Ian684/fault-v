# P6 peak power from windowed gate-level activity (H2 so2, 2026-12-17)

Evidence class: ASIC_ESTIMATED (OpenROAD report_power on the routed so2 layout with SAIF activity from a SIM run).

## Method

- `peak_gls.py` reruns the E45 gate-level simulation (`../gls/run_gls.py`: so2 netlist, C08 speech workload, 40 ns
  clock, functional cell models, check pass + replay pass, 24/24 output words required). It uses the same preparation and
  comparison code. The replay pass writes one SAIF per window instead of E45's single active window. Each SAIF is
  expanded to instance pins exactly as `../gls/map_saif.py` does.
- `run_power_windows.sh` runs `../power_saif_h2.tcl` once per window: so2 ODB, TT 25 °C 1.80 V library, nominal-RC SPEF,
  signed-off SDC.
- Pass 1: 21 windows of 1,000 cycles (40 µs) covering the E45 active interval [24622, 45560).
  Pass 2: 20 windows of 50 cycles (2 µs) inside the highest pass-1 window.

## Results (TT, nominal RC)

| Quantity | Power | Receipt |
|---|---:|---|
| E45 active average (20,938 cycles) | 42.18 mW | e45_gls_20261217T051211Z_d26f35/power/active_nom.log |
| 1,000-cycle windows: min / mean / max | 41.54 / 42.18 / **43.24 mW** (max at [33622, 34622)) | p6_peak_gls_20261217T135841Z_014ef4 |
| 50-cycle windows inside [33622, 34622): min / max | 42.12 / **43.78 mW** (max at [33822, 33872)) | p6_peak_gls_20261217T140943Z_c90540 |

The 2 µs peak is 3.8 % above the active average. The SRAM macros are a constant 25.17 mW in every window (60 % of the
total): the TT SRAM liberty gives clock-driven internal power that does not depend on the read/write pattern. The
variation comes from the standard cells. Combinational power varies most: 0.92 mW in the quietest 1,000-cycle window and
2.26 mW in the first 50-cycle window. Clock power is 8.17 mW throughout.

## Limits

- Functional (zero-delay) simulation: no glitch power. The SDF flow (`../../sdf/`) could provide timed activity; it is
  not used here.
- TT corner and nominal RC only; one workload (C08 speech, the so2 stream). The scan-shift estimate (about 101 mW at
  50 % activity) is the test-mode upper reference (PRESILICON P6 row).
- Window averages, not instantaneous current: a 2 µs window does not show the per-edge di/dt that sizes decoupling.
  That needs a dynamic IR / current-waveform analysis, which is not available in this flow.
- SRAM power is the liberty model's view (TT), not a characterised measurement.
- The SAIF pin files (about 1 MB each, 41 files) stay in the run directories and are not committed. Their sha256 hashes
  are in each meta.json (`mapped`).
