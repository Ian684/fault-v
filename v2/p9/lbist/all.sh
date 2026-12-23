#!/bin/bash
# all.sh <repo v2> <work> <chains> <longest chain> <channels in> <channels out> <warm-up>   everything of this item, about 12 minutes
set -euo pipefail
V2=$1 W=$2 CH=$3 LEN=$4 CIN=$5 COUT=$6 WARM=$7; H=$V2/p9/lbist; R=$HOME/fv2_asic; mkdir -p "$W"; cd "$W"
S1=$R/design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v; image=sha256:62371fe7; ms=$R/ppa/atpg/r1/minisat
mkdir -p src/p9/lbist src/asic/h2d/atpg; cp "$H/lbist.cpp" src/p9/lbist/; cp "$V2/asic/h2d/atpg/atpg.cpp" src/asic/h2d/atpg/
g++ -O3 -march=native -std=c++17 -pthread -I$ms/include -o lbist src/p9/lbist/lbist.cpp $ms/lib/libminisat.a -lz 2> build.log
python3 -B "$H/gen.py" "$CH" "$CIN" "$COUT" "$WARM" g22 > gen.log
python3 -B "$H/gen.py" "$CH" 4 4 16 g44 >> gen.log; python3 -B "$H/gen.py" "$CH" 1 1 32 g11 >> gen.log
# test points on the netlist that has only the bypass, the wrapped pins and the reset weighting
bash "$H/flow.sh" "$V2" "$W" insert base > insert.log
python3 -B "$H/chains.py" base.nl.v map_base/lib.lib base h2="$S1" > chains.log
./lbist points base g22.cfg tp patterns=65536 control=128 observe=256 rounds=8 > points.log
python3 -B "$H/points.py" base tp.points points.json >> points.log
bash "$H/flow.sh" "$V2" "$W" insert h2l points.json >> insert.log
bash "$H/flow.sh" "$V2" "$W" scan h2l "$CH" "$LEN" >> insert.log
python3 -B "$H/chains.py" h2l_scan.nl.v map_base/lib.lib h2l h2="$S1" >> chains.log
# coverage
job() { local n=$1; shift; ./lbist "$@" > "$n.log" 2>&1 || { echo "$n failed"; tail -3 "$n.log"; exit 1; }; }
job selftest selftest h2l g22.cfg st patterns=1048576 threads=4 & a=$!
(job st64k selftest h2l g22.cfg st64k patterns=65536 threads=4; job topup compress h2l g22.cfg topup start=st64k.faults threads=4) & b=$!
job plain compress h2l g22.cfg plain plain=1 threads=4 & c=$!
job c22 compress h2l g22.cfg c22 threads=4 & d=$!
wait $a $b $c $d
job c44 compress h2l g44.cfg c44 threads=7 & a=$!
job c11 compress h2l g11.cfg c11 threads=7 & b=$!
wait $a $b
# area and timing of s1 (H2), H2D and H2L
mkdir -p area; cd area; cp ../map_base/lib.lib .; cp $R/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib sram.lib; cp "$H/sta.tcl" "$H/h2l_test.sv" .
cp "$S1" s1.v; cp ../h2l_scan.nl.v h2l.v; cp $R/ppa/h2d/scan_8/h2d_scan.nl.v h2d.v; cp ../g22.svh h2l_cfg.svh; cp ../g22_def.svh def.svh
grep -A3 "^MACRO sky130_sram_2kbyte" $R/macros/sky130_sram_2kbyte_1rw1r_32x512_8.lef | grep -h SIZE > sram.size || grep -m1 "^ *SIZE" $R/macros/sky130_sram_2kbyte_1rw1r_32x512_8.lef > sram.size
printf 'set_driving_cell sky130_fd_sc_hd__inv_2\nset_load 33.442\n' > abc.sdc
dock() { docker run --rm --network none --user "$(id -u):$(id -g)" --memory=5000m -v "$PWD:/w" -w /w "$@" < /dev/null; }
for n in s1 h2d h2l; do
    case $n in s1) hold=();; h2d) hold=(-e "CASE=scan_enable_0");; h2l) hold=(-e "CASE=test_mode scan_enable_0");; esac
    dock -e NET=$n.v -e TOP=fault_v_asic_top "${hold[@]}" $image sta -exit -no_splash sta.tcl > $n.sta 2>&1 &
    dock $image yosys -q -p "read_liberty -lib lib.lib; read_verilog $n.v; tee -o $n.stat stat -liberty lib.lib" > $n.ylog 2>&1 &
done
dock $image yosys -q -p "read_liberty -lib lib.lib; read_verilog -sv def.svh h2l_test.sv; synth -flatten -top h2l_test; dfflibmap -liberty lib.lib -dont_use sky130_fd_sc_hd__*edf*; abc -liberty lib.lib -constr abc.sdc -D 40000 -dont_use sky130_fd_sc_hd__*lpflow* -dont_use sky130_fd_sc_hd__*_0 -dont_use sky130_fd_sc_hd__*_1; opt_clean -purge; tee -o test.stat stat -liberty lib.lib; write_verilog -noattr test.nl.v" > test.ylog 2>&1 &
wait; cd ..
# hardware against model
for s in equal pdk good; do timeout 1500 python3 -B "$H/check.py" "$V2" "$W" $s > check_$s.log 2>&1 & done; wait
for s in faults badtap; do timeout 1500 python3 -B "$H/check.py" "$V2" "$W" $s > check_$s.log 2>&1 & done; wait
sha256sum "$S1" lbist *.cfg *.svh points.json tp.points h2l.nl.v h2l_scan.nl.v h2l.net h2l.map c22.vec st.faults c22.faults plain.faults > files.sha256
echo ALL_DONE
