# P7 | Caravel carrier and bond worksheet

**THEORETICAL · DRAFT · no physical package release.** The [H2C map](../asic/h2c/pinmap.csv)
(approved 2026-12-23) specifies wrapper indices. The [wrapper](../asic/h2c/rtl/user_project_wrapper.v)
also names four user supplies and four returns under USE_POWER_PINS. Neither
source specifies lead numbers. A chipIgnite order code, bond drawing and
revision-matched Caravel datasheet are absent from this design basis.

U1 represents a proposed removable carrier on a 2 × 30, 2.54 mm header.
Numbers below are our header contacts only. The mating carrier still needs
design. Do not place a bare IC on this footprint. For each row the unknown
physical pin column applies individually to **every** member, including all
replicated power and return bonds. Expand one row per bond on receipt of
the approved drawing, then cross-probe both mating views.

```text
H2C wrapper -> Caravel mux / pad ring -> unknown die pad & bond
             -> unknown package lead -> future adapter -> U1 -> bench
```

| Logical pad or proposed function | U1 | Board destination | Caravel ball (WLCSP 6x10) | QFN-64 pin (efabless breakout) |
|---|---:|---|---|---|
| mprj_io[0..4] startup / debug | 1–5 | J1.2–6 | WLCSP D7 E9 F9 E8 F8 (JTAG, SDO, SDI, CSB, SCK) | 31 32 33 34 35 |
| [5] unused, tentative management RX link open | 6 | J1.7, J30.2 | WLCSP E7 (ser_rx) | 36 |
| [6] optional management TX | 7 | J1.8, J28.2, J29.3 | WLCSP F7 (ser_tx) | 37 |
| [7] unused | 8 | J1.9 | WLCSP E5 (irq) | 41 |
| [8] boot and firmware RX | 9 | J2.2, J29.2 | WLCSP F5 (shared with flash2_csb; keep user flash off) | 42 |
| [9] firmware TX | 10 | J2.3, J27.2 | WLCSP E4 (shared with flash2_sck) | 43 |
| [10..11] GPIO inputs 0..1 | 11–12 | J2.4–5 | WLCSP F4 E3 (shared with flash2_io[0..1]) | 44 45 |
| [12..15] GPIO outputs 0..3 | 13–16 | J2.6–9 | WLCSP F3 D3 E2 F1 | 46 48 50 51 |
| [16..17] running, boot_error | 17–18 | J2.10–11 | WLCSP E1 D2 | 53 54 |
| [18..27], [28..37] unused | 19–28, 29–38 | J3.2–11, J4.2–11 | WLCSP D1 C1 C2 B1 B2 A1 C3 A3 B4 A4 / B5 A5 B6 A6 A7 C8 B8 A8 B9 A9 | 55 57 58 59 60 61 62 2 3 4 / 5 6 7 8 11 12 13 14 15 16 |
| VCCD1, VCCD2, management VCCD | 39–41 | separate sensed 1.8 V | WLCSP F2 A2 A10 | 49 63 18 |
| VDDA1, VDDA2, management VDDA, VDDIO | 42–45 | separate sensed 3.3 V | WLCSP D4 C7 F10 C4 | 40/47 9 30 17/64 |
| VSSD1, VSSD2, VSSD, VSSA1, VSSA2, VSSA, VSSIO | 46–52 | common return proposal | WLCSP F6 B7 E6 B3; VSSD/VSSA/VSSIO common on C5 C6 D5 D6 (see note) | 39 10 23 38/52 1 20 29/56; pad 65 thermal |
| CLK_IN, RESET_N | 53–54 | TP1, TP2 | WLCSP C9 B10 | 22 21 |
| management flash CS_N, SCK, MOSI, MISO | 55–58 | TP3–6, J34.2–5 | WLCSP C10 D8 D10 D9 (flash_io[0], flash_io[1]) | 24 25 26 27 |
| management GPIO ready, optional user clock 2 | 59–60 | TP7, TP8 | WLCSP E10 (gpio); user_clock2 has no ball (internal) | 28; none |

**Ball column source (checked 2026-12-19, ADR-0036):** caravel-harness.readthedocs.io/en/latest/pinout.html,
Table 1 (6 x 10 WLCSP, 3.2 x 5.3 mm, 0.5 mm bump pitch, standard Caravel package; all 38 mprj_io appear once).
That page's Table 2 lists the common ground as C5, C6, D5, D7, but its grid puts mprj_io[0] on D7 and ground on D6:
the grid is used here; confirm on the shuttle's bond drawing before layout. The QFN-64 column (9 x 9 mm, 0.5 mm pitch, exposed
pad 65; pin 19 N/C) comes from the Caravel symbol of efabless/caravel_board
`hardware/breakout/caravel-M.2-card-QFN/caravel-M.2-card-QFN.kicad_sch` (all 65 numbers present once; read
2026-12-19). That is efabless's own breakout board, not a package drawing: use it if the chips arrive in QFN. The
user_clock2 net is internal to the harness (no ball). Pads 8-11 double as the user-area flash (flash2) pins:
management firmware must leave user flash disabled.

## Release blockers (status 2026-12-19, ADR-0036)

- CHECKED: both package views. WLCSP 6 x 10 (3.2 x 5.3 mm, 0.5 mm bump pitch, standard package, caravel-harness
  pinout.html) and QFN-64 (9 x 9 mm, 0.5 mm pitch, exposed pad tied to ground, pin 19 N/C, efabless QFN breakout
  symbol). Every logical pad and supply above has a ball and a pin; replicated QFN supplies (vdda1 40/47, vddio
  17/64, vssa1 38/52, vssio 29/56) must all be bonded on the adapter.
- CHECKED: special functions of the shared pads (mprj_io[0] JTAG, [1..4] housekeeping SPI SDO/SDI/CSB/SCK, [5]/[6]
  management UART, [7] irq, [8..11] user flash), clock C9 / QFN 22 (3.3 V CMOS), resetb B10 / QFN 21 (sense
  inverted = active low), management GPIO E10 / QFN 28. H2C uses none of 0..4 and 7, and only user mode on 8..11.
- DECIDED: which package is ordered is a shuttle/order choice (user's money); the adapter footprint follows that
  choice using the matching column above. No other pin data is missing.
- BENCH ONLY (needs the physical part; cannot be checked before silicon): bond lengths and parallel wires, package
  RLC/IBIS models, thermal impedance. The THEORETICAL estimate below is the stand-in until then.

## First-order package sensitivity · THEORETICAL

Assume a single straight 2 mm long, 25 µm diameter wire with resistivity
2.4 × 10⁻⁸ Ω m. R = ρl/(πr²) ≈ 98 mΩ. The isolated straight-wire estimate
L ≈ 2 × 10⁻⁷ l [ln(2l/r) − 0.75] gives 2.0 nH with lengths in metres.
An illustrative lead area 0.5 mm² over a plane 0.1 mm away with relative
permittivity 4 gives C ≈ ε₀ εr A/d = 0.18 pF. At 23.4 mA that wire alone
drops about 2.3 mV. At 10 mA/ns the inductive term is about 20 mV per wire.
These are sensitivity examples. Add return, lead, pad, ESD, adapter and
trace models separately. Parallel DC paths may reduce R, while coupled
inductance needs the actual bond geometry. No package limit follows.
