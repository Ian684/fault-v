# Changelog

## 2.0.0-rc1 (2026-12-17, local release candidate, not published)

Fault-V 2.0 "Diamond" relative to the 1.0 baseline (`78ac5da`). Every result keeps its evidence class (SIM,
THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED, ASIC_ESTIMATED); PASS rows are self-assessments until the independent
review of G11. Status of every row: `docs/acceptance/ACCEPTANCE.csv`; summary: `STATUS.md`.

### Added
- 2.0 SoC: hardware streaming state engine (sequencer, rings, layer table, DOT4 descriptor engine), ABI v1, compiler
  `tools/fv2c.py`, firmware `runtime/fw2` (G5-G7).
- PYNQ-Z2 board target fv2-pynq-k4_75 (G8, BOARD_MEASURED; 75 MHz met, 100 MHz not).
- G10 frozen benchmark: 1,992 records, R01/R05 SUPPORTED, R02/R03/R04 NOT_SUPPORTED; board run of the primary cell.
- H2 ASIC (sky130, ROUTED sign-off so2, G9): DRC/LVS/antenna 0, setup/hold clean at 25 MHz on 3 RC corners,
  40 MHz met, 50 MHz not; EM screen, fill, IR, identities, floorplan trials, equal-area comparison (E49).
- H2T-0: latent sequencer/MMIO fixes in a separate tree `rtl/h2t/` (H2 unchanged); spec `spec/h2t_arch.md` v0.3.3.
- Release checker `scripts/release_check.py` (audit/build/verify) with tests.

### Negative results kept
- G0 C2 NO_GO; G1 primary model -3.5 pp on test (target <= 2 pp); G8 100 MHz not met; R02-R04 NOT_SUPPORTED;
  R07 H-P rejected (1.42x head cost); H2 per-area behind CV32E40P on some small-hop GAP cells; SS corner fails at
  25 MHz (P3, to be repaired on H2T).

### Open
- E45 workload activity power, E54 final audit, E56 final report, R06, R08, G11 independent review; silicon is out of
  reach (no tape-out, no measurement).
