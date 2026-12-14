# ADR-0031: G9 H2 sign-off flow (k5r) — ECO repair rounds, decap fill, fill tech c

- **Date:** 2026-12-14
- **Status:** ACCEPTED (agent decision under the owner's delegation; the owner may overturn it).
- **Evidence:** EV-G9-SO2 (`evidence/g9/so2/`), `G09_REPORT.md`, `asic/h2/G9_ROUTING_HANDOVER.md` (round-by-round history).

## 1. Decision

H2 sign-off uses implementation `p860x590k5r` (die 2,644 x 3,607 um, 18 SRAM macros `sky130_sram_2kbyte_1rw1r_32x512_8`),
signoff attempt **so2**, which is **SIGNOFF_VERDICT PASS** on every check of `asic/h2/signoff/signoff_verdict.py`. The checks
and limits are the ones used for so1 (FAIL), unchanged. The flow departs from a plain LibreLane run in the ways below; each
one is a design or flow change, never a changed limit, waiver or exception.

## 2. Deviations from the plain flow

1. **Manual ECO detailed-route rounds** (`asic/h2/flow/eco/`, H1 W24 mechanism): the full route ended with shorts and
   417 antenna nets; rounds r1-r5 cleared named nets and rerouted to DRC 0, then diode-only antenna rounds ant2-ant4
   (`ECO_ANT_MODE=diode_only`, margin 0) to antenna 0.
2. **Signoff SDC walker** (`gen_signoff_sdc.py`, db6f046): accepts clkbuf/dlygate hops and ignores antenna diodes when
   locating the reset synchronizer; the exception set is the H1 one (reset_n only to the 3 SET_B pins; each async input only
   to its first sampling flop). Tests 7/7.
3. **Post-route repair rounds rc1-rc5** (`asic/h2/flow/rc/`, ported from H1 by Codex gpt-6.3-astra, reviewed and tested):
   resize / rebuffer / dlygate hold repair from the 3-RC STA violator lists, reroute of only the touched nets, diode tail.
   rc3 (wire-only reroute of clock net clknet_1_1_0_clk on met3-met5) made the result worse and is kept as a failed run;
   rc4 restarted from rc2 with two new plan rules: split a clock net whose driver is already clkbuf_16 (one clkbuf_16 per
   side, halfway to the load group) and upsize buf_4+ drivers instead of stacking buffers on routing-detour nets.
4. **Decap cells in FillInsertion** (`prepare_post.py`, c833b09): `sky130_fd_sc_hd__decap_12/8/6/4/3` before plain fill
   cells. so1 failed FOM sliding density in 185 windows because NSDM/PSDM block FOM dummy fill in standard-cell rows; decaps
   supply diffusion there (and decoupling). An earlier proposal to waive FOM density as macro-intrinsic was based on a wrong
   premise (fill does go inside the macro footprints) and was withdrawn before it was committed.
5. **Native fill tech c** (`signoff/fill/mk_tech_c.sh`, 24da30f): derived from H1's dense-FOM-b (FOM pass-2 slot gap
   1320 -> 600; MET5 obstruction grow 3000 -> 1600; medium grow removed) to close MET5 density; pattern reuse keyed on the
   tech sha256. The BEOL fill DRC needs 12 GB with decaps (7 GB was OOM-killed).

## 3. Result (so2)

3-RC TT 25 MHz STA (nom/min/max): setup WS +8.40 ns, hold WS +0.137 ns, 0 setup/hold/slew/cap/fanout violations.
KLayout DRC 0; antenna 0; LVS 0 errors (negative control 43, fails as required); static IR worst 0.585 mV; sliding density
0 failed windows on FOM, POLY, LI, MET1-MET5; FOM geometry, dummy grid screens pass; BEOL fill DRC 0 items / 155 categories.

## 4. Not covered (open)

Average EM (E43 PARTIAL), >= 3 placement trials (E44), power mapping and 40/50 MHz sweep (E45), capacity/identity record
against H1 (E41). Only the TT corner library is used (multi-corner PVT is PRESILICON P3). Nothing here is silicon evidence.
