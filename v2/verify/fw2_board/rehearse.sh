#!/bin/bash
# rehearse.sh <v2> <k4|h2t> <work folder>: builds rehearsal.so (RTL of the board payload in Verilator, with stream_host.c) for board_host.py --lib. Runs in WSL.
# The RTL files are those of the bitstream. Verilator 5.020 does not take default values of input ports: they are removed from a copy, every such port is connected here.
set -e
v2=$1; target=$2; w=$3; here=$v2/verify/fw2_board
mkdir -p $w/rtl; cd $w
r=$v2/rtl; z=$r/v1_zmmul_p
files="$z/fault_v_pkg.sv $z/a_stream_pkg.sv $(ls $z/*.sv | grep -v -e fault_v_pkg.sv -e a_stream_pkg.sv -e fault_v_soc.sv -e fault_v_asic_top.sv)
 $r/feed/fv2_dot_engine2.sv $r/state/fv2_ring_chk.sv $r/bounds/fv2_cert_unit.sv $r/state/fv2_seq.sv $r/soc/fv2_mem.sv $r/soc/fv2_mmio.sv $r/soc/fv2_soc.sv
 $r/fpga/sky130_sram_fpga.sv $r/board/fv2_board_impl.sv"
list=""
for f in $files; do
    if [ $target = h2t ] && [ -e $r/h2t/$(basename $f) ]; then f=$r/h2t/$(basename $f); fi
    sed -E "s/^( *input +logic( *\[[^]]*\])? +(sin_valid|sin_data|uart_rx)) *= *[^,]*,/\1,/" $f > rtl/$(basename $f); list="$list rtl/$(basename $f)"
done
if [ $target = h2t ]; then for m in h2t_csr h2t_clint h2t_plic h2t_div h2t_pmp; do cp $r/h2t/$m.sv rtl/; list="$list rtl/$m.sv"; done; fi
cp $here/stream_host.c stream_host_c.c
verilator --cc --build -j 8 -O3 --x-assign fast --x-initial fast -Wno-fatal -Wno-lint -Wno-style --top-module fv2_board_impl \
    -GCAND_ID=4 -GCPU_REQ_REG=1 -GCPU_REQ_DEC=1 -CFLAGS "-fPIC -O2 -DREHEARSAL" --Mdir obj $list > build.log 2>&1 || { tail -30 build.log; exit 1; }
inc=$(verilator --getenv VERILATOR_ROOT)/include
gcc -O2 -fPIC -DREHEARSAL -c stream_host_c.c -o host.o
g++ -O2 -fPIC -shared -o rehearsal.so -Iobj -I$inc -I$inc/vltstd $here/rehearse.cpp host.o obj/Vfv2_board_impl__ALL.a obj/libverilated.a -lpthread 2> link.log || { tail -20 link.log; ls obj | head -40; exit 1; }
ls -la rehearsal.so
