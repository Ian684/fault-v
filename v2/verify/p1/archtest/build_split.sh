#!/bin/bash
# Build the seven oversized rv32i tests as split parts (split_tests.py), with the same compile/link/Spike steps as build.sh.
# Usage (WSL): bash build_split.sh <out dir>    Output: <out>/I/<test>_pK/{dut.elf,spike.elf,imem.hex,dmem.hex,sig.range,spike.sig}
set -u
H=$(cd "$(dirname "$0")" && pwd); O=$1; mkdir -p $O/I $O/src
A=$HOME/fv2_tools/src/riscv-arch-test-3/riscv-test-suite
SPIKE=/mnt/e/Codex/fault-v-ecosystem/.tooling/spike-build-lf/spike
CC=riscv64-unknown-elf-gcc; OC=riscv64-unknown-elf-objcopy; NM=riscv64-unknown-elf-nm; march=rv32i_zicsr
sha256sum $SPIKE > $O/spike.sha256
try() {  # try() <test> <lo> <hi>: build blocks lo..hi; if it does not link into 16 KiB, split in half
  local t=$1 lo=$2 hi=$3 p d
  python3 $H/split_tests.py $A/rv32i_m/I/src/$t.S range $lo $hi $O/src/$t; p=${t}_b$lo-$hi; d=$O/src/$t/$p
  if $CC -march=$march -mabi=ilp32 -nostdlib -nostartfiles -static -T $H/link.ld -I$H -I$A/env -DXLEN=32 -DTEST_CASE_1=True \
       -o $d/dut.elf $d/$p.S 2> $d/dut.cc.log && \
     $CC -march=$march -mabi=ilp32 -nostdlib -nostartfiles -static -T $H/link_spike.ld -I$H -I$A/env -DFV2_SPIKE -DXLEN=32 -DTEST_CASE_1=True \
       -o $d/spike.elf $d/$p.S 2> $d/spike.cc.log; then echo $p >> $O/src/$t/parts; return; fi
  rm -rf $d
  if [ $lo = $hi ]; then echo "$t block $lo: single test case exceeds the 16 KiB IMEM" | tee -a $O/not_run.txt; return; fi
  local mid=$(( (lo + hi) / 2 )); try $t $lo $mid; try $t $((mid + 1)) $hi
}
: > $O/not_run.txt
for t in beq-01 bge-01 bgeu-01 blt-01 bltu-01 bne-01 jal-01; do
  rm -rf $O/src/$t; mkdir -p $O/src/$t; : > $O/src/$t/parts
  n=$(python3 $H/split_tests.py $A/rv32i_m/I/src/$t.S count); try $t 0 $((n - 1))
  echo "$t blocks $n parts $(wc -l < $O/src/$t/parts)"
  for p in $(cat $O/src/$t/parts); do d=$O/src/$t/$p; D=$O/I/$p; mkdir -p $D; cp $d/$p.S $D/
    $CC -march=$march -mabi=ilp32 -nostdlib -nostartfiles -static -T $H/link.ld -I$H -I$A/env -DXLEN=32 -DTEST_CASE_1=True -o $D/dut.elf $D/$p.S
    $CC -march=$march -mabi=ilp32 -nostdlib -nostartfiles -static -T $H/link_spike.ld -I$H -I$A/env -DFV2_SPIKE -DXLEN=32 -DTEST_CASE_1=True -o $D/spike.elf $D/$p.S
    $OC -O binary -j .text $D/dut.elf $D/text.bin; $OC -O binary -j .data -j .tohost $D/dut.elf $D/data.bin
    python3 - $D <<'PY'
import sys, struct
d = sys.argv[1]
t = open(d + '/text.bin', 'rb').read(); t += b'\0' * (-len(t) % 4)
w = list(struct.unpack('<%dI' % (len(t) // 4), t))
open(d + '/imem.hex', 'w').write('\n'.join('%08x' % x for x in w) + '\n')
b = open(d + '/data.bin', 'rb').read(); b += b'\0' * (-len(b) % 4)
open(d + '/dmem.hex', 'w').write('\n'.join('%08x' % x for x in struct.unpack('<%dI' % (len(b) // 4), b)) + '\n')
open(d + '/sizes', 'w').write('%d %d\n' % (len(w), len(b) // 4))
PY
    lo=$($NM $D/dut.elf | awk '/ begin_signature$/{print $1}'); hi=$($NM $D/dut.elf | awk '/ end_signature$/{print $1}')
    echo "$(( (0x$lo - 0x10000000) / 4 )) $(( (0x$hi - 0x10000000) / 4 ))" > $D/sig.range
    timeout 120 $SPIKE --isa=$march --priv=m -m0x80000000:0x8000 +signature=$D/spike.sig +signature-granularity=4 $D/spike.elf > $D/spike.log 2>&1; echo $? > $D/spike.exit
    echo "OK $p $(cat $D/sizes) spike_exit $(cat $D/spike.exit) words $(wc -l < $D/spike.sig)"
  done
done
