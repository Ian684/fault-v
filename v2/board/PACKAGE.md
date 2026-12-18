# P7 | Caravel carrier and bond worksheet

**THEORETICAL · DRAFT · no physical package release.** The [H2C map](../asic/h2c/pinmap.csv)
specifies wrapper indices. The [wrapper](../asic/h2c/rtl/user_project_wrapper.v)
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

| Logical pad or proposed function | U1 | Board destination | Physical lead / ball |
|---|---:|---|---|
| mprj_io[0..4] startup / debug | 1–5 | J1.2–6 | TO VERIFY against the Caravel datasheet |
| [5] unused, tentative management RX link open | 6 | J1.7, J30.2 | TO VERIFY against the Caravel datasheet |
| [6] optional management TX | 7 | J1.8, J28.2, J29.3 | TO VERIFY against the Caravel datasheet |
| [7] unused | 8 | J1.9 | TO VERIFY against the Caravel datasheet |
| [8] boot and firmware RX | 9 | J2.2, J29.2 | TO VERIFY against the Caravel datasheet |
| [9] firmware TX | 10 | J2.3, J27.2 | TO VERIFY against the Caravel datasheet |
| [10..11] GPIO inputs 0..1 | 11–12 | J2.4–5 | TO VERIFY against the Caravel datasheet |
| [12..15] GPIO outputs 0..3 | 13–16 | J2.6–9 | TO VERIFY against the Caravel datasheet |
| [16..17] running, boot_error | 17–18 | J2.10–11 | TO VERIFY against the Caravel datasheet |
| [18..27], [28..37] unused | 19–28, 29–38 | J3.2–11, J4.2–11 | TO VERIFY against the Caravel datasheet |
| VCCD1, VCCD2, management VCCD | 39–41 | separate sensed 1.8 V | TO VERIFY against the Caravel datasheet |
| VDDA1, VDDA2, management VDDA, VDDIO | 42–45 | separate sensed 3.3 V | TO VERIFY against the Caravel datasheet |
| VSSD1, VSSD2, VSSD, VSSA1, VSSA2, VSSA, VSSIO | 46–52 | common return proposal | TO VERIFY against the Caravel datasheet |
| CLK_IN, RESET_N | 53–54 | TP1, TP2 | TO VERIFY against the Caravel datasheet |
| management flash CS_N, SCK, MOSI, MISO | 55–58 | TP3–6, J34.2–5 | TO VERIFY against the Caravel datasheet |
| management GPIO ready, optional user clock 2 | 59–60 | TP7, TP8 | TO VERIFY against the Caravel datasheet |

## Release blockers

- TO VERIFY against the Caravel datasheet — harness and shuttle revision,
  package family, pin count, dimensions, pitch, orientation, exposed pad,
  thermal path, pin-one and bottom/top views, NC, reserved and additional
  analog, reference, test, strap and flash pins. Reconcile all omissions
  and any multiplexed or internally common pins before freezing U1.
- TO VERIFY against the Caravel datasheet — management and pad rail names,
  voltages, return ties, user area dependencies, decoupling, isolation,
  off-state currents, sequencing and electrical limits detailed in BOARD_SPEC.
- TO VERIFY against the Caravel datasheet — debug/JTAG availability and mux,
  housekeeping SPI versus boot SPI, UART assignments and ready GPIO, clock
  path to wb_clk_i, user_clock2 bond and unused bias, reset polarity and
  propagation to wb_rst_i. No direct WB pins are assumed.
- TO VERIFY against the Caravel datasheet — actual conductor stack, bond
  lengths, parallel wires, mutual coupling, return geometry, RLC/IBIS
  models and thermal impedance.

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
