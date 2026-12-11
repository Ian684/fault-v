#!/bin/bash
# Build riscv-arch-test 3.9.1 rv32i_m/{I,M} tests twice (DUT halt / Spike halt), run Spike, write per-test DUT images.
# Usage (WSL): bash build.sh <out dir>   Output per test: <out>/<suite>/<test>/{dut.elf,spike.elf,imem.hex,dmem.hex,sig.range,spike.sig}
set -u
H=$(cd "$(dirname "$0")" && pwd); O=$1; mkdir -p $O
A=$HOME/fv2_tools/src/riscv-arch-test-3/riscv-test-suite
SPIKE=/mnt/e/Codex/fault-v-ecosystem/.tooling/spike-build-lf/spike
CC=riscv64-unknown-elf-gcc; OC=riscv64-unknown-elf-objcopy; NM=riscv64-unknown-elf-nm
for suite in I M; do
  march=rv32i_zicsr; [ $suite = M ] && march=rv32im_zicsr
  for src in $A/rv32i_m/$suite/src/*.S; do
    t=$(basename $src .S); D=$O/$suite/$t; mkdir -p $D
    for v in dut spike; do
      def=""; ld=link.ld; [ $v = spike ] && { def=-DFV2_SPIKE; ld=link_spike.ld; }
      $CC -march=$march -mabi=ilp32 -nostdlib -nostartfiles -static -T $H/$ld -I$H -I$A/env $def \
          -DXLEN=32 -DTEST_CASE_1=True -o $D/$v.elf $src 2> $D/$v.cc.log || { echo "BUILD_FAIL $suite $t $v"; continue 2; }
    done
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
    timeout 120 $SPIKE --isa=$march --priv=m -m0x80000000:0x8000 +signature=$D/spike.sig +signature-granularity=4 \
        $D/spike.elf > $D/spike.log 2>&1; echo $? > $D/spike.exit
    echo "OK $suite $t $(cat $D/sizes) sig $(cat $D/sig.range) spike_exit $(cat $D/spike.exit) spike_words $(wc -l < $D/spike.sig 2>/dev/null)"
  done
done
