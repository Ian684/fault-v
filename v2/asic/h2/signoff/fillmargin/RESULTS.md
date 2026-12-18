# P6 — timing margin against metal-fill capacitance (H2 so2)

Evidence class **ROUTED** (STA on the signed-off so2 layout and its OpenRCX SPEF). Receipt:
`v2/evidence/runs/p6_fillmargin_so2_20261217T115259Z_0c2a91/` (fc.log, fm.log, meta.json with input hashes).

## Why a sensitivity and not an extraction

so2's metal fill exists only in the GDS (`fill/final_fill/filled.gds.gz`, KLayout). OpenRCX extracts from the odb,
which has no fill, and OpenROAD's `density_fill` has no sky130 rules file in this PDK install. So the fill's real
capacitance increase is **not measured**. Instead the extracted parasitics are scaled and STA is rerun: the result is
the capacitance increase each corner tolerates.

Two methods, same corners and periods as the P3 multi-corner signoff (TT/nom 40 ns, SS/max 45 ns, FF/min 40 ns):

* **Capacitance scaling** (`run_cap_scale_h2.sh`, `scale_spef.awk`): every ground cap, coupling cap and D_NET total in
  the SPEF × F; resistances unchanged. Controls: the unmodified SPEF (`raw`) and F = 1.0 through the scaler give
  identical numbers, so the scaler itself changes nothing.
* **Net-delay derate** (`run_net_derate_h2.sh`): `set_timing_derate -net_delay` early and late × F. Wire delay only;
  pin-load effects on cell delay are not included, so this is the weaker bound.

## Results (worst slack, ns)

| Corner | Cap ×1.0 setup / hold | ×1.1 | ×1.2 | ×1.5 |
|---|---|---|---|---|
| TT nom 40 ns | +8.689 / +0.146 | +8.265 / +0.123 | +7.831 / +0.102 | +6.554 / +0.039 |
| SS max 45 ns | +0.501 / +0.547 | **−0.270** / +0.502 | **−1.130** / +0.457 | **−6.192** / +0.323 |
| FF min 40 ns | +12.823 / +0.014 | +12.561 / **−0.001** | +12.300 / **−0.016** | +11.535 / **−0.060** |

Max-slew / max-cap violation counts (cap scaling): TT 0/0 at ×1.0, 136/22 at ×1.1, 1199/132 at ×1.2; SS 14,486/1,424
already at ×1.0 (as in P3), 17,286/1,719 at ×1.1; FF 0/0 up to ×1.5.

Net-delay derate (wire delay only): even ×2.0 keeps every corner positive (SS setup +0.107, FF hold +0.009), so the
risk comes from the load the extra capacitance puts on the drivers, not from wire RC alone.

## What this means

* Break-even by linear interpolation: **SS/45 ns setup tolerates about +6.5 % capacitance, FF hold about +9.4 %.**
  TT keeps positive slack at +50 %.
* At SS the 45 ns point has no room for fill. An earlier estimate here (+20 % needs about 46.2 ns) assumed slack grows
  1:1 with the period; the measured sweep below shows it grows only 0.5 ns per ns, so that estimate was wrong.
* FF hold is the tighter real risk (14 ps baseline margin, and hold cannot be fixed by slowing the clock).

## SS period sweep (2026-12-18)

Receipt `v2/evidence/runs/p6_fillmargin_ss47_20261218T025157Z_3d7ca1/` (same odb and max SPEF, hashes checked).
`cap_scale_h2.tcl` now takes `FM_POINTS` / `FM_FACTORS` from the environment; the default sweep is unchanged.

| SS max, period | Cap ×1.0 setup / hold | ×1.2 | ×1.5 |
|---|---|---|---|
| 46 ns | +1.001 / +0.547 | −0.630 / +0.457 | −5.192 / +0.323 |
| 47 ns | +1.501 / +0.547 | **−0.130** / +0.457 | −4.192 / +0.323 |
| 48 ns | +2.001 / +0.547 | **+0.370** / +0.457 | −3.192 / +0.323 |

The worst setup slack rises 0.5 ns per 1 ns of period, so the limiting path is a half-cycle path. +20 % capacitance
needs about 47.3 ns; +50 % would need about 54.4 ns. The raw and ×1.0 rows match, so the scaler is again neutral.

## Decisions (owner delegated the choice, 2026-12-18)

1. **SS operating point: 48 ns (20.8 MHz) with fill margin.** It is the first whole-ns period measured to hold +20 %
   capacitance (+0.37 ns). TT and FF stay at 40 ns (25 MHz). 45 ns stays recorded as the no-fill SS point. This only
   restates the slow-corner frequency; no layout, netlist or check threshold changes.
2. **Hold margin: not a G9 re-signoff now.** The next place-and-route of H2 (any re-layout, e.g. the Caravel / H2C
   integration) must set a resizer hold slack margin of at least 50 ps. Until then FF hold holds up to about +9.4 %
   capacitance, and this limit is stated wherever the so2 layout is quoted.
3. A true fill extraction needs fill in the odb (write a sky130 `density_fill` rules file from the PDK fill rules, or
   import the KLayout fill shapes) and an extractor that models floating fill. Not done.
