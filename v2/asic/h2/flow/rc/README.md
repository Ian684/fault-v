# H2 k5r post-route RC ECO

Run from the repository root in WSL with the existing H2 workspace and Docker setup.
Use a fresh round name matching `rc[0-9]+[a-z]*`. Each round starts from the same
frozen so1 baseline. A new name does not continue a previous round.

```bash
export FV2_ASIC_ROOT="$HOME/fv2_asic"
source v2/asic/h2/flow/rc/rc_env.sh
I="$FV2_ASIC_ROOT/ppa/$PPA/$impl"
S=v2/asic/h2/flow/rc
(cd "$S" && python3 test_rc_h2.py)
bash "$S/run_rc_h2.sh" rc1
```

The runner reserves `$I/rc/rc1` before starting. It refuses existing round,
route or signoff artifacts. Keep failed rounds for diagnosis. Run one chain at
a time. The scripts mount the workspace at `/work` and use the H2 LibreLane
digest with at most 8000m per container.

## Inputs and plan

* `inputs/k5r_so1_frozen.odb` must match the ODB referenced by
  `runs/h2_eco_r8/01-openroad-detailedrouting/state_out.json` under `$I`.
  Keep `config_route.json` and the original `runs/h2b_route` DRT input state.
* The host parser reads `signoff/so1/runs/so1/1-openroad-fillinsertion/$top.nl.v`
  and `signoff/so1/runs/so1_sta/1-openroad-staprepnr/{nom,min,max}_tt_025C_1v80/`.
  It maps `checks.rpt` pins to nets, takes hold data pins from `min.rpt`,
  and merges `violator_list.rpt` to cover truncated path lists. Diode pins count
  toward loads. The parser targets flat Sky130 named connections and explicit
  SRAM bit concatenations.
* Keep the Ciel sky130A HD TT 025C 1v80 Liberty file, macros, signoff deck,
  and `h1ref` files used by so1. The runner expects a single matching TT library.

For a Python-only preview without physical wire lengths, use a fresh directory.

```bash
P=$(mktemp -d)
python3 "$S/rc_inventory_h2.py" "$I/signoff/so1/runs/so1_sta/1-openroad-staprepnr" \
  "$I/signoff/so1/runs/so1/1-openroad-fillinsertion/$top.nl.v" "$P/reports.json"
python3 "$S/rc_plan_h2.py" "$P/reports.json" \
  "$FV2_ASIC_ROOT"/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib "$P/plan"
```

The chain uses OpenDB to check the report mapping and load counts and obtain
physical names, drivers, signal types and routed lengths. Inspect
`rc/rc1/{reports.json,inventory.json,plan.json,plan.tcl}`. H1 sizing uses the
smallest stronger family member meeting 1.15 times the larger of actual cap
and old Liberty max cap scaled by the slew ratio. A data net over 1200 µm
or beyond the family gets a driver-side `buf_4`. Clocks only get larger
`clkbuf` cells, using the largest available if the target is out of reach.
Eligible hold sinks get one `dlygate4sd3_1`, or two below −0.40 ns.
Review `skipped` for protected SRAM/diode endpoints and drivers, clock limits
and unsupported cases. Skips confer no waiver.

## Stages and outputs

1. A applies the plan with LibreLane's repair step, fixes macro and diode sites
   during detailed placement (10 µm displacement bound per axis), and drops
   wires on added, resized or moved cells. See `rc/rc1/runs/repair` and
   `rc/rc1/dirty_nets.txt`.
2. B strips a scratch copy. C globally routes that copy. C1 isolates dirty
   CLOCK nets for C2 on met3–met5. C2 is skipped when none are dirty.
   D copies only dirty guides into `rc/rc1/reguide.odb` and verifies cells,
   connectivity and retained wires. Logs are in `rc/rc1/*.log`.
3. E calls `run_eco_h2.sh` with `ECO_ROUTE_RUN=h2b_route`, an empty additional
   clear list, 64 iterations, no diode repair and no plateau watcher.
   Inspect `eco/rrc1.log` and `runs/h2_eco_rrc1/*-openroad-detailedrouting/eco_result.json`.
   Native DRC and antenna counts must both be zero to proceed.
4. The existing H2 post flow runs without `--dry` under `signoff/rc1` for fill
   insertion, stream-out, KLayout DRC, antenna checks and RCX. Regenerated
   reviewed SDC and the three SPEFs feed OpenSTA 3.1. See `signoff/logs/rc1*.log`
   and `signoff/rc1/runs/{rc1,rc1_sta}/final/metrics.json`.
5. `rc/rc1/inputs.json` and `route_sha256.json` record initial and routed hashes.
   `sha256.json` combines inputs and outputs including the plan, ODBs, filled
   netlist, SPEFs and metrics. The final `RC_CHAIN_END` line reports each
   stage's exit code or `skipped`. The chain stops at the first failure.

## Clean RC result

`metrics_check.json` uses the post and STA checks from `signoff_verdict.py`.
KLayout DRC must be zero. At least one post antenna count must exist and
every reported antenna count checked by the verdict must be zero. Aggregate
and each nom/min/max corner (plus additional reported corners) require finite
setup and hold worst slack ≥ 0 ns and zero setup, hold, max slew, max cap and
max fanout violations. Missing required values fail.

Full G9 signoff still requires the complete signoff chain and its verdict,
including LVS, shifted-pin negative control, IR and fill screens. Use a fresh
signoff tag for that run to avoid reusing this round's STA outputs.
