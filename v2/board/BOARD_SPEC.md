# Fault-V 2.0 | P7 bench board

**THEORETICAL · DRAFT design files only.** Blocked for fabrication and power.
Use the [bond worksheet](PACKAGE.md), [bench gates](../bringup/BRINGUP_PLAN.md)
and [H2C handoff](../asic/h2c/README.md) together. The adapter and external
instruments are required. No board target or pin freeze is implied.

```text
7 limited 5 V feeds -> individual LDOs --+
7 programmable rail inputs (optional) --+-> selectors -> shunts -> U1 adapter
                                                          |          |
J5 regulated AUX3V3 -> 7 high-side amps <-----------------+          |
                    -> XO --+            amps -> LOG headers        |
J31 SMA --------------------+-> J32 -> 33 ohm -> clock -------------+
SW1 / U16 / J33 open drain hold ----------------> reset ------------+
U17 SPI flash <--------------------------------> management --------+
USB UART A -> J27 -> J29 <- pad 6 <- management -> J28 -> USB UART B
                      |                               | RX option J30
                      +-> pad 8    pad 9 -> J27       |
J1..4 probe headers <-------------------------- pads 0..37
```

## Power and shmoo

| Domain proposal | LDO / monitor | 5 V / selector / LOG |
|---|---|---|
| VCCD1 adjustable user core | U2 / U3 | J6 / J7 / J8 |
| VCCD2 second user | U4 / U5 | J9 / J10 / J11 |
| VCCD management | U6 / U7 | J12 / J13 / J14 |
| VDDA1 user | U8 / U9 | J15 / J16 / J17 |
| VDDA2 user | U10 / U11 | J18 / J19 / J20 |
| VDDA management | U12 / U13 | J21 / J22 / J23 |
| VDDIO pads and peripherals | U14 / U15 | J24 / J25 / J26 |

J5 and each 5 V input use pin 1 positive and 2 ground. LDO targets are
1.8 V for VCCD* and 3.3 V for VDDA* and VDDIO. Each selector takes a 1–2
shorting cap for local regulation. For programmable operation remove the cap,
leave the corresponding 5 V input off and connect **positive to 2 and return
to 3**. Never short 2–3. Use J7 for the core sweep. Change wiring unpowered.
Use separately limited programmable feeds for first power and independent
sequencing. A limit upstream of an LDO cannot establish a precise load limit.

LOG pins 1–5 are ground, shunt high, load, amplifier output, ground. Route
Kelvin pairs from resistor terminals, keep the load probe near the adapter
and add local ceramic bypass at every actual package supply. Use a continuous
return plane subject to the approved return map. Keep switching lines away
from sense pairs. Place low-capacitance TVS at signal entries with short
returns and power TVS at inputs. Shared nets have one schematic clamp each.
Reassess physical distance for multiple connectors on a net.

For each 0.1 Ω shunt, I = (Vhigh − Vload)/0.1 or approximately
(Vout − Voffset)/5 A with voltages in V and gain 50. At 100 mA the
burden is 10 mV, dissipation 1 mW and ideal output 0.5 V. This is a sizing
example. Determine usable range from output swing, offset, gain error,
common mode, shunt temperature, regulator dissipation (Vin − Vout)I and
approved limits. Calibrate zero and slope against a known load on every
channel, check drift and bandwidth, sample Vload and I together and integrate
Vload × I over the same trigger window. Log baseline, uncertainty, rail
breakdown and raw waveforms. VDDIO includes flash, supervisor and pull loads.
AUX excludes the DUT and powers the XO and amplifiers. Separate rail readings
cannot isolate individual blocks sharing a die rail.

[H2 datasheet](../docs/datasheet/H2_DATASHEET.md) and [limits](../docs/datasheet/LIMITS.md)
supply comparison values only. H2 so2 **ROUTED** TT 1.80 V, 25 MHz C08 active
42.18 mW over 837.5 µs and idle 40.59 mW over 40 µs imply **THEORETICAL**
23.43 and 22.55 mA if assigned to one rail, just 4.42 mV output difference.
Resolve well below that after calibration or report unresolved. H2
**ASIC_ESTIMATED** window averages up to 43.78 mW and the separate ~101 mW
scan proxy establish neither H2C inrush nor instantaneous peak limits.

## Clock, reset and observation

- J32 1–2 selects the 25 MHz XO. 2–3 selects J31, a high-impedance SMA
  input without a parallel terminator. Specify amplitude at the load, account
  for reflections and verify the waveform at TP1. Use one source at a time.
  J33 holds reset low independently of SW1 and the IO-only supervisor.
  Use external sequencing to hold through all rail and clock checks. AUX
  can start the XO early. Prevent back-drive by isolating sources until
  destinations can accept them. TP2 observes the proposed external reset.
  Neither TP proves WB state. Confirm management configuration and internal
  clock/reset behavior before use. H2C expects continuous WB, active-high
  WB reset, release after three edges and output enable after four.
- J1 reserves startup and conditional JTAG/housekeeping access. Leave high
  impedance. J2 covers boot, GPIO and status. J3–4 expose spares. Each has
  ground at both ends. TP9–12 mirror 8, 9, 16, 17. Hold GPIO 10–11 steady
  through halt. Probe 12–15 with a high-impedance analyzer.
- U17 is proposed single SPI with WP and HOLD pulled high. J34 pin 1 ground,
  2–5 CS, clock, controller out, controller in, 6 VDDIO reference. Prefer
  preprogrammed flash. Require confirmed bus release before external drive.
  Load management firmware, preserve 0–4, configure 8–17, enable user
  interface and confirm TP7 ready and two idle bits before host boot.
- J27 and J28 take separate external 3.3 V USB-UART cables wired **cable
  TX, cable RX, GND**. No USB supply connection. J29 1–2 selects host TX,
  2–3 selects management TX on 6 for flash payload boot. Fit one only.
  J28 monitors 6. Leave J30 open pending approval of optional RX on 5.
  J27 monitors 9 in both modes. Pull 8 high and 10–11 low. Use 8N1,
  f_WB/217 (nominal 115200 at 25 MHz), verify divider and retune per point.
  Observe 16 running and 17 error. Reset to reload after success.
- Internal LA requires management firmware to enable input sampling with
  la_oenb all ones and export repeated stable reads over management TX.
  Disconnect 6 from 8 for telemetry. Low to high words are debug_status,
  fault_pc, fault_addr and trap_cause. No LA package bus, stream, scan or
  Wishbone loader is provided. External analyzer headers see pads only.

Start with unpowered continuity. Missing limits block power. Follow approved
ramp and shutdown orders, check isolation and load readings at each enable,
and stop for limiting, heat, contention or back-power. At each approved
voltage/frequency point assert reset before changes, settle, verify actual
mV and Hz, release, repeat handoff, bad CRC, K, echo, GPIO, CPU and AI tests.
Retest boundaries and baseline. Archive failures and blocked points per
[bring-up instructions](../bringup/README.md). Instrument drivers remain
bench-specific.

## Verification before release

- CHECKED 2026-12-19 (caravel-harness.readthedocs.io latest: pinout.html, maximum-ratings.html,
  external-clock.html; ADR-0036): ball map in [PACKAGE.md](PACKAGE.md); vccd/vccd1/vccd2 1.8 V (VCCD range
  1.62-1.98 V), vdda/vdda1/vdda2 and vddio 3.3 V (VDDIO listed 1.8-5.0 V in a table whose columns are min/typ/max,
  so it is not clear whether these are absolute limits: use 3.3 V), junction -40 to 100 C, V_OH >= 0.8 VDDIO,
  V_OL <= 0.4 V, GPIO 0 to VDDIO and up to 50 MHz, management clock 0-40 MHz from a 3.3 V CMOS source on C9
  (H2C plans 25 MHz), resetb "sense inverted" (active low, our reading). Not on those pages: rail sequencing,
  ramp rates, inrush, clock duty/jitter/VIH/VIL, reset pulse width (see the reference-board item below).
- CHECKED against the efabless reference board (efabless/caravel_board, hardware/development/caravel-dev-v5-M.2
  schematic and chipignite README, read 2026-12-19): it powers 1.8 V and 3.3 V from two TAR5S-family LDOs with no
  sequencer, feeds vccd2/vdda1/vdda2 separately from headers, clocks the chip from a 10 MHz DSC6001 MEMS oscillator
  (external clock selectable), resets with a pushbutton, and boots from a W25Q32JVSSIQ SPI flash. No sequencing,
  ramp or reset-width rule is published (caravel-harness has no power or reset page). Our choices follow the
  reference board: independent feeds, management 3.3 V and 1.8 V first, user domains after, reset held low by
  J33/MCP120 until all rails are up; 25 MHz clock (inside the documented 0-40 MHz).
- CHECKED BOM (manufacturer pages or datasheets, 2026-12-19): MCP1700T-1802E/TT and -3302E/TT (In Production;
  SOT-23 pin 1 GND, 2 VOUT, 3 VIN; VIN 2.3-6.0 V, abs. max 6.5 V; 200 mA below 2.5 V out, 250 mA above; stable
  with 1 uF ceramic, our 4.7 uF X7R is within that), INA180A2IDBVR (Active; pinout A 1 OUT 2 GND 3 IN+ 4 IN- 5 VS;
  gain 50; VS 2.7-5.5 V; VCM -0.2-26 V), MCP120T-300I/TT (In Production; open drain, active low, no internal
  pull-up so R12 10k is needed; trip 2.85/2.925/3.0 V min/typ/max, below the 3.135 V minimum of a 3.3 V +-5 % rail;
  tRPU 150/350/700 ms; SOT-23 1 RST 2 VDD 3 VSS), Winbond W25Q32RVCSJM (Mass Production; replaces W25Q32JVSSIQ,
  which Winbond marks N = not recommended for new design; 2.7-3.6 V; SOP-8 208 mil, pins 1 /CS 2 DO 3 /WP 4 VSS
  5 DI 6 CLK 7 /HOLD 8 VCC as before), Abracon ASE-25.000MHZ-LC-T (Active; 3.3 V CMOS, 3.2 x 2.5 mm; pin 1
  tri-state: high or open runs; bypass across pins 2 and 4, so 2 GND, 4 VDD; KiCad footprint
  Oscillator_SMD_Abracon_ASE), Nexperia PESD3V3U1UA,115 (Production; SOD323, 3.3 V, 2.6 pF) and PESD5V0S1BA
  (Production; SOD323, bidirectional) for the 5 V inputs, Amphenol RF 132134 (Active; straight through-hole SMA,
  50 ohm). Headers, 0805 resistors/capacitors and test pads are commodity parts.
- CHECKED: KiCad 10.0.8 ERC on the generated schematic: 0 errors, 0 warnings (footprint names fixed for the XO and
  the 208-mil SOIC); `check_netlist.py` PASS.
- BENCH ONLY (needs the chips and a built board): management sender, sampled LA export, isolation with vccd1 off,
  GPIO mux, UART timing, reset and clock propagation, inrush and rail ramp on the real board. Approve the sweep
  grid, interlocks and shutdown procedure before bench use.
