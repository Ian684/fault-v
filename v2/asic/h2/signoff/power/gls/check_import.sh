#!/usr/bin/env bash
# From the worktree root in Ubuntu-D. Supply the evidence directory.
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
run=$(realpath "$1")
root=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
image=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
for window in active idle; do
    saif=$window.pins.saif
    if [[ -f "$run/$saif.gz" ]]; then saif+=.gz; fi
    docker run --pull=never --rm -i --user "$(id -u):$(id -g)" \
        -v "$root:/work:ro" -v "$run:/data:ro" -e SAIF="/data/$saif" \
        "$image" openroad -no_splash -exit /dev/stdin > "$run/$window.pins.import.log" 2>&1 <<TCL
set so2 /work/ppa/$PPA/p860x590k5r/signoff/so2
read_db [glob \$so2/runs/so2/*-openroad-fillinsertion/$TOP.odb]
read_liberty [glob /work/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib]
read_liberty /work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib
read_sdc \$so2/sdc/constraints_reviewed.sdc
read_saif -scope tb_gls/dut \$::env(SAIF)
report_activity_annotation -report_unannotated
set disconnected 0
foreach inst [[ord::get_db_block] getInsts] {
    foreach term [\$inst getITerms] {
        if {[\$term getNet] == "NULL" && [[\$term getMTerm] getSigType] == "SIGNAL"} {
            puts "OPEN [\$inst getName]/[[\$term getMTerm] getName]"
            incr disconnected
        }
    }
}
puts "Disconnected \$disconnected"
TCL
    tail -n 10 "$run/$window.pins.import.log"
done
