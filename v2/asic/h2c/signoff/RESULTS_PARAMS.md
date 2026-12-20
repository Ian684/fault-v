# H2C parameter validation

Local branch `codex/h2cso`, baseline `cd2a3a3`. Only offline tests were run. The H2C driver, WSL, Docker, OpenROAD and physical flows were never launched.

## Files

Paths relative to `v2/asic/`. The H2 scripts read FV2_PPA and FV2_TOP. The shared Docker launchers forward exported overrides only when set. The benches accept a compile-time top supplied by the Python drivers. The ECO Tcl files and tops.py required no literal replacements.

```text
h2/flow/eco/bins.sh
h2/flow/eco/bins_latest.sh
h2/flow/eco/eco_ant.sh
h2/flow/eco/eco_k4_r1.sh
h2/flow/eco/eco_k5_ant1.sh
h2/flow/eco/eco_k5_ant5.sh
h2/flow/eco/eco_k5_ant6.sh
h2/flow/eco/eco_k5_r2.sh
h2/flow/eco/eco_k5_r3.sh
h2/flow/eco/eco_k5j_ant1.sh
h2/flow/eco/eco_k5j_ant2.sh
h2/flow/eco/eco_k5r_ant1.sh
h2/flow/eco/eco_k5r_ant2.sh
h2/flow/eco/eco_k5r_ant3.sh
h2/flow/eco/eco_k5r_ant4.sh
h2/flow/eco/eco_k5r_r2.sh
h2/flow/eco/eco_k5r_r3.sh
h2/flow/eco/eco_k5r_r4.sh
h2/flow/eco/eco_k5r_r5.sh
h2/flow/eco/make_clear_list.sh
h2/flow/eco/marker_nets.sh
h2/flow/eco/nets_from_rpt.sh
h2/flow/eco/peek_r3.sh
h2/flow/eco/resume_snap.sh
h2/flow/eco/rpt_iter.sh
h2/flow/eco/run_eco_h2.sh
h2/flow/eco/run_place_eco.sh
h2/signoff/build_core_lvs_view.py
h2/signoff/check_sliding_density_h2.py
h2/signoff/dock.sh
h2/signoff/dry_k5j.sh
h2/signoff/em/run_em_h2.sh
h2/signoff/fill/check_full_fom_h2.py
h2/signoff/fill/compose_fill.py
h2/signoff/fill/repair_fom_fill.py
h2/signoff/fill/repair_li_fill.py
h2/signoff/fill/run_fill.sh
h2/signoff/fill/run_native_fill.py
h2/signoff/fillmargin/run_cap_scale_h2.sh
h2/signoff/fillmargin/run_net_derate_h2.sh
h2/signoff/g9_k5r_so1.sh
h2/signoff/g9_k5r_so1_sta.sh
h2/signoff/g9_k5r_so2.sh
h2/signoff/gen_signoff_sdc.py
h2/signoff/identity_manifest.py
h2/signoff/power/gls/check_import.sh
h2/signoff/power/gls/run_gls.py
h2/signoff/power/gls/tb_gls.sv
h2/signoff/power/peak/peak_gls.py
h2/signoff/power/peak/run_power_windows.sh
h2/signoff/power/run_power_h2.sh
h2/signoff/power/run_power_saif_h2.sh
h2/signoff/prepare_lvs_sta.py
h2/signoff/prepare_post.py
h2/signoff/probe_tops.sh
h2/signoff/pvt/run_pvt_h2.sh
h2/signoff/run_density.sh
h2/signoff/run_flow.sh
h2/signoff/run_signoff.sh
h2/signoff/run_sramcmp.sh
h2/signoff/sdf/run_sdf_gls.py
h2/signoff/sdf/run_sdf_h2.sh
h2/signoff/sdf/tb_sdf.sv
h2/signoff/signoff_verdict.py
h2/signoff/verify_core_lvs_view.py
h2c/signoff/PORTING_NOTES.md
h2c/signoff/README.md
h2c/signoff/RESULTS_PARAMS.md
h2c/signoff/h2c_so1.sh
h2c/signoff/test_params.py
```

## Commands from the repository root

The project venv failed to launch its base interpreter. Plain Python was available by adding the bundled interpreter directory to PATH. Git Bash was selected explicitly to avoid the system WSL launcher.

```powershell
../venv/Scripts/python.exe --version
# Unable to create process using the configured Python312 executable
$env:Path="C:/Users/anton/.cache/codex-runtimes/codex-primary-runtime/dependencies/python;$env:Path"; $env:PYTHONUTF8=1;
python --version
# Python 3.12.14
python -B v2/asic/h2c/signoff/test_params.py
# Ran 3 tests in 1.024s
# OK
python -B v2/asic/h2/signoff/test_gen_signoff_sdc.py
# Ran 7 tests in 2.693s
# OK
@'
shopt -s globstar
files=(v2/asic/h2/{signoff,flow/eco}/**/*.sh v2/asic/h2c/signoff/h2c_so1.sh)
for f in "${files[@]}"; do bash -n "$f" || exit 1; done
echo "${#files[@]} syntax checks passed"
'@ | & 'C:/Program Files/Git/bin/bash.exe' -s
# 51 syntax checks passed
git grep -nE 'ppa/h2/|fault_v_asic_top' -- 'v2/asic/h2/flow/eco/*.sh' 'v2/asic/h2/signoff/*.sh' 'v2/asic/h2c/signoff/*.sh' | Where-Object { $_ -notmatch 'FV2_TOP:-fault_v_asic_top' } | Measure-Object
# Count    : 0
git diff --check
# no output
```

The path test evaluates assignments, path expressions, cell selectors and filenames from source without loading EDA dependencies. The SDC test executes the generator with synthetic netlists, including rejection of a single H2C receiver. The driver comparison reads the README and shell file as text.

```text
build_core_lvs_view.py ppa/h2 fault_v_asic_top
check_sliding_density_h2.py ppa/h2 fault_v_asic_top
fill/check_full_fom_h2.py ppa/h2 fault_v_asic_top
fill/compose_fill.py ppa/h2 fault_v_asic_top
fill/repair_fom_fill.py ppa/h2 fault_v_asic_top
fill/repair_li_fill.py ppa/h2 fault_v_asic_top
fill/run_native_fill.py ppa/h2 fault_v_asic_top
gen_signoff_sdc.py ppa/h2 fault_v_asic_top
identity_manifest.py ppa/h2 fault_v_asic_top
power/gls/run_gls.py ppa/h2 fault_v_asic_top
power/peak/peak_gls.py ppa/h2 fault_v_asic_top
prepare_lvs_sta.py ppa/h2 fault_v_asic_top
prepare_post.py ppa/h2 fault_v_asic_top
sdf/run_sdf_gls.py ppa/h2 fault_v_asic_top
signoff_verdict.py ppa/h2 fault_v_asic_top
verify_core_lvs_view.py ppa/h2 fault_v_asic_top
build_core_lvs_view.py ppa/h2c fault_v_h2c_top
check_sliding_density_h2.py ppa/h2c fault_v_h2c_top
fill/check_full_fom_h2.py ppa/h2c fault_v_h2c_top
fill/compose_fill.py ppa/h2c fault_v_h2c_top
fill/repair_fom_fill.py ppa/h2c fault_v_h2c_top
fill/repair_li_fill.py ppa/h2c fault_v_h2c_top
fill/run_native_fill.py ppa/h2c fault_v_h2c_top
gen_signoff_sdc.py ppa/h2c fault_v_h2c_top
identity_manifest.py ppa/h2c fault_v_h2c_top
power/gls/run_gls.py ppa/h2c fault_v_h2c_top
power/peak/peak_gls.py ppa/h2c fault_v_h2c_top
prepare_lvs_sta.py ppa/h2c fault_v_h2c_top
prepare_post.py ppa/h2c fault_v_h2c_top
sdf/run_sdf_gls.py ppa/h2c fault_v_h2c_top
signoff_verdict.py ppa/h2c fault_v_h2c_top
verify_core_lvs_view.py ppa/h2c fault_v_h2c_top
```

A separate one-off `python -B -` comparison loaded the five host scripts using `git show cd2a3a3:v2/asic/h2/signoff/<script>` and current sources. It used temporary synthetic route/RCX states, placeholder ODB, LEF-interface manifest, GDS files, TT template and the SDC test netlist. With both variables absent, all 18 compared files matched byte-for-byte (17 generated files and one shared input manifest). These covered identity_manifest, prepare_post, gen_signoff_sdc, prepare_lvs_sta and signoff_verdict. Missing metrics deliberately produced FAIL. With both H2C overrides and a second RX chain, none contained the old path or top, and the inherited STA design was H2C.

```text
H2 identical files 18
H2C clean 18
```

This comparison excludes actual tool output. Self-reported script digests in native fill and GLS provenance necessarily change when sources change. Timing fields and real physical reports were not compared.

## Open TO CHECK items

See [PORTING_NOTES.md](PORTING_NOTES.md) for locations and evidence. Review the route and base identity, diode and PG connections, actual macro views and pin labels, deck and fill settings, mapped reset and both RX chains, synchronous Wishbone budgets and unconstrained paths, H1 STA fields, corner libraries, IR limits and EM assumptions. Separate activity, power, SDF and GLS studies still need H2C fixtures and a verified netlist. No clean route, measured timing, or signoff pass is claimed.

## RC parameterisation (2026-12-20)

Under `v2/asic/h2/flow/rc/` changed README.md, g9_rc2.sh, g9_rc3.sh, g9_rc4.sh, g9_rc_next.sh, rc_antenna_tail_h2.sh, run_rc_h2.sh and rc_state_h2.py. Added rc_env.sh. Under `v2/asic/h2c/signoff/` added h2c_rc1.sh and h2c_so2.sh and updated test_params.py, PORTING_NOTES.md and RESULTS_PARAMS.md.

PowerShell from the repo root, using Git Bash for syntax only. Python output below omits the existing per-script path listing.

```powershell
../venv/Scripts/python.exe -B v2/asic/h2/flow/rc/test_rc_h2.py
# .........
# Ran 9 tests in 0.095s
# OK
../venv/Scripts/python.exe -B v2/asic/h2c/signoff/test_params.py
# ....
# Ran 4 tests in 4.446s
# OK
$r="v2/asic/h2/flow/rc"; $s="v2/asic/h2c/signoff"
$files=Get-ChildItem "$r/*.sh","$s/h2c_rc1.sh","$s/h2c_so2.sh"; foreach($f in $files){ & 'C:/Program Files/Git/bin/bash.exe' -n $f.FullName; if ($LASTEXITCODE) {exit 1}; "OK $($f.Name)" }; git grep --untracked -nE 'ppa/h2/|fault_v_asic_top' -- $r
# OK g9_rc2.sh
# OK g9_rc3.sh
# OK g9_rc4.sh
# OK g9_rc_next.sh
# OK rc_antenna_tail_h2.sh
# OK rc_env.sh
# OK run_rc_h2.sh
# OK h2c_rc1.sh
# OK h2c_so2.sh
# v2/asic/h2/flow/rc/rc_env.sh:4:top=${FV2_TOP:-fault_v_asic_top}
# v2/asic/h2/flow/rc/rc_state_h2.py:9:TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'
```

The RC fixture checks both implementations and tops, post and route identity, changed frozen bytes, residual antennas, and failing versus passing hold. A separate inline `../venv/Scripts/python.exe -B -` comparison ran prepare and grt with both variables unset on identical synthetic inputs against pre-change HEAD and the working tree.

```text
H2 byte-identical ['clock.json', 'config_clock.json', 'config_grt.json', 'config_repair.json', 'grt.json', 'inputs.json', 'repair.json']
```

TO CHECK on the actual run per [RC rounds](PORTING_NOTES.md#rc-rounds) are route and tail identities, step numbering, TT libraries and three SPEFs, SRAM and clock mapping, hold cells and skipped pins, split geometry, placement and routing hotspots, PG/diode checks, setup and hold, UART and WB constraints, FOM-c density, memory and full signoff. No driver, Docker, WSL or OpenROAD flow was run. No physical result is claimed.
