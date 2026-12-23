#!/bin/bash
# synth.sh <work> <period in ns> <name=source folder[:top module]> ...   sky130 cells of one module, by default the CPU core alone
# (fault_v_cpu, no SRAM), before placement, TT
# ABC_START: other first steps for ABC, for a core on which the default ones crash; then for both cores that are compared.
# Same recipe for every core, so only differences count. Prints: name, cell area, flops, worst register-to-register path.
set -eu
W=$1 T=$2; shift 2; IMG=sha256:62371fe7; A=~/fv2_asic; L=$A/pdk/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
mkdir -p "$W"; cd "$W"; cp "$L" lib.lib
DU=; for x in '*_0' '*_1' '*edf*' '*sdf*' '*lpflow*' '*probe*' '*dlclk*'; do DU="$DU -dont_use sky130_fd_sc_hd__${x#__}"; done
printf 'set_driving_cell sky130_fd_sc_hd__inv_2\nset_load 33.442\n' > abc.sdc
ps=$(python3 -c "print(int(float('$T')*1000))")
echo "${ABC_START:-strash; ifraig; scorr; dch -f}; map -B 0.9 -D $ps; topo; buffer -c -N 10; upsize -D $ps; dnsize -D $ps; stime -p" > abc_$T.scr
cat > sta.tcl <<'T'
read_liberty lib.lib
read_verilog $::env(NET)
link_design $::env(TOP)
create_clock -name clk -period $::env(PERIOD) [get_ports clk]
set regs [all_registers -clock_pins]
report_checks -path_delay max -from $regs -to [all_registers -data_pins] -format full_clock_expanded -digits 2
T
one() { n=$1_$2; top=${4:-fault_v_cpu}; rm -rf "$n"; mkdir "$n"; cp "$3"/*.sv "$n"/; rm -f "$n"/*tb_*.sv; cat > $n.ys <<Y
plugin -i slang
read_liberty -lib lib.lib
read_slang --top $top $(cd "$W"; ls $n/*.sv | tr '\n' ' ')
hierarchy -check -top $top
synth -flatten -top $top
opt -purge
dfflibmap -liberty lib.lib$DU
opt
abc -liberty lib.lib -constr abc.sdc -script abc_$2.scr$DU
opt_clean -purge
hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO
setundef -zero
splitnets
opt_clean -purge
tee -o $n.stat stat -liberty lib.lib
write_verilog -noattr -noexpr -nohex -nodec $n.v
Y
docker run --rm --network none --user $(id -u):$(id -g) -v "$W:/w" -w /w $IMG yosys -q -l $n.log $n.ys > $n.out 2>&1 < /dev/null || { tail -5 $n.out; return; }
docker run --rm --network none --user $(id -u):$(id -g) -e NET=$n.v -e TOP=$top -e PERIOD=$2 -v "$W:/w" -w /w $IMG sta -exit -no_splash sta.tcl > $n.sta 2>&1 < /dev/null || true
area=$(grep -oE "Chip area for.*: [0-9.]+" $n.stat | tail -1 | awk '{print $NF}'); flops=$(grep -E "__(dfxtp|dfrtp|dfstp|dfxbp)" $n.stat | awk '{for(i=1;i<=NF;i++) if ($i ~ /^[0-9]+$/) {s+=$i; break}} END {print s}')
slack=$(grep -oE "[-0-9.]+ +slack" $n.sta | head -1 | awk '{print $1}')
echo "{\"core\": \"$1\", \"period\": $2, \"area_um2\": $area, \"flops\": $flops, \"slack_ns\": $slack}"; }
for v in "$@"; do f=${v#*=}; m=${f##*:}; [ "$m" = "$f" ] && m=; one "${v%%=*}" "$T" "${f%:*}" $m & done; wait
