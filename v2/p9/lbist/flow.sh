#!/bin/bash
# flow.sh <repo v2> <work> insert <name> [points.json]     <work>/<name>.nl.v: the H2 netlist (s1) with the test hardware of insert.py
# flow.sh <repo v2> <work> scan <name> <chains> <length>   <work>/<name>_scan.nl.v: full scan with OpenROAD DFT
set -euo pipefail
V2=$1 W=$2 step=$3 n=$4; H=$V2/p9/lbist R=$HOME/fv2_asic; mkdir -p "$W"; cd "$W"
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
P=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); LIB=$R/$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
S1=$R/design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v
dock() { docker run --rm --network none --user "$(id -u):$(id -g)" --memory=12000m -v "$R:/work:ro" -v "$W:/w" -v "$V2:/v2:ro" "$@"; }
if [ "$step" = insert ]; then
    d=map_$n; rm -rf "$d"; mkdir "$d"; cp "$LIB" "$d/lib.lib"; cp "$R/macros/blackbox.v" "$H/dft.v" "$H/map.ys" "$d/"
    printf 'set_driving_cell sky130_fd_sc_hd__inv_2\nset_load 33.442\n' > "$d/abc.sdc"
    python3 -B "$H/insert.py" "$S1" "$d/in.v" ${5:+"$5"} > "$n.insert.json"; cat "$n.insert.json"
    dock -w "/w/$d" "$image" yosys -q -l map.log map.ys > "$d/out.txt" 2>&1 || { tail -20 "$d/out.txt"; exit 1; }
    grep -iE "warn" "$d/map.log" | sort | uniq -c | head -5 || true
    mv "$d/out.nl.v" "$n.nl.v"; cp "$d/out.stat" "$n.stat"; grep -E "Chip area for" "$n.stat"
else
    O=scan_$n; rm -rf "$O"; mkdir "$O"
    sed 's/-max_chains \$::env(D_CHAINS)/& -max_length $::env(D_LENGTH)/' "$V2/asic/h2d/scan_h2d.tcl" > "$O/scan.tcl"; grep -q max_length "$O/scan.tcl"
    dock -w "/w/$O" -e D_LIB=/work/$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib \
      -e D_SRAM_LIB=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib -e D_TLEF=/work/$P/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef \
      -e D_LEF=/work/$P/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef -e D_SRAM_LEF=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.lef \
      -e D_NET="/w/$n.nl.v" -e D_OUT="/w/$O" -e D_CHAINS="$5" -e D_LENGTH="$6" "$image" openroad -exit -no_splash scan.tcl > "$O/scan.log" 2>&1 || { tail -20 "$O/scan.log"; exit 1; }
    grep -E "^(H2D_DONE|\[ERROR)" "$O/scan.log"; mv "$O/h2d_scan.nl.v" "${n}_scan.nl.v"
fi
