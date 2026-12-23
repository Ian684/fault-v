#!/bin/bash
# synth.sh <repo v2> <work> : H2C core top, plain with the usual sync-reset flops (ref), plain (cg0) and with clock gating of enable groups of at least 4, 8, 16 flops
set -eu
V2=$1 W=$2; IMG=sha256:62371fe7; A=~/fv2_asic; P=$A/pdk/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A; L=$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
rm -rf "$W"; mkdir -p "$W/src"; cd "$W"; cp "$L" lib.lib; cp $A/macros/blackbox.v src/
i=0; : > files; while read -r f; do f=${f%$'\r'}; [ -n "$f" ] || continue; n=$(printf %02d $i)_$(basename "$f"); cp "$V2/$f" src/$n; echo src/$n >> files; i=$((i+1)); done < "$V2/asic/h2c/synth/sources.txt"
# The cells that the H2C flow does not use: drive 0 and 1, enable, scan and low-power flops and cells.
DU=; for x in '*_0' '*_1' '*edf*' '*sdf*' '*lpflow*' '*probe*' '*dlclk*'; do DU="$DU -dont_use sky130_fd_sc_hd__${x#__}"; done
printf 'set_driving_cell sky130_fd_sc_hd__inv_2\nset_load 33.442\n' > abc.sdc
echo 'strash; ifraig; scorr; dch -f; map -B 0.9 -D 40000; topo; buffer -c -N 10; upsize -D 40000; dnsize -D 40000; stime -p' > abc.scr
sha256sum src/* lib.lib > inputs.sha256
# -nosdff: with a plain opt the sync reset goes back into the flop ($_SDFFE_), and clockgate then stops the clock during reset.
one() { n=$1; cat > $n.ys <<Y
plugin -i slang
read_liberty -lib lib.lib
read_slang --top fault_v_h2c_top $(tr '\n' ' ' < files) src/blackbox.v
hierarchy -check -top fault_v_h2c_top
synth -flatten -top fault_v_h2c_top
opt_dff -simple-dffe
dfflegalize -cell \$_DFF_P_ x -cell \$_DFFE_PP_ x -cell \$_DFF_PN?_ x -cell \$_DFFE_PN?P_ x
$( [ $n = ref ] && echo 'opt -purge' || printf 'opt -nosdff -purge\nselect -assert-none t:$_SDFF* t:$_SDFFCE*' )
autoname t:\$_DFF*
$( [ $n = cg0 ] || [ $n = ref ] || echo "clockgate -pos sky130_fd_sc_hd__dlclkp_4 GATE:CLK:GCLK -min_net_size ${n#cg}" )
tee -o $n.icg select -count t:sky130_fd_sc_hd__dlclkp_4
dfflibmap -liberty lib.lib$DU
opt
abc -liberty lib.lib -constr abc.sdc -script abc.scr$DU
opt_clean -purge
hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO
setundef -zero
splitnets
opt_clean -purge
check
tee -o $n.stat stat -liberty lib.lib
write_verilog -noattr -noexpr -nohex -nodec $n.v
Y
docker run --rm --user $(id -u):$(id -g) -v "$W:/w" -w /w $IMG yosys -q -l $n.log $n.ys; echo "$n rc $?"; }
for n in ref cg0 cg4 cg8 cg16; do one $n & done; wait
grep -H "Warn" cg*.log | grep -v "unique mess" | cut -c1-160 | head -8; for n in ref cg0 cg4 cg8 cg16; do echo "== $n"; grep -hE "Chip area for|dlclkp|dfxtp|dfrtp|dfstp" $n.stat; done
sha256sum cg*.v > outputs.sha256; cat cg*.icg
