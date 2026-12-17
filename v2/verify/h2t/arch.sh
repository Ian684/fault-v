#!/bin/bash
set -eu
H=$(cd "$(dirname "$0")/../p1/archtest" && pwd)
A=$HOME/fv2_tools/src/riscv-arch-test-3/riscv-test-suite
cd "$1"
git -C "$A" rev-parse HEAD
# Fallback for unexpected traps. The privilege prologue replaces mtvec.
sed -e 's/\r$//' -e 's/^#define RVMODEL_BOOT$/#define RVMODEL_BOOT .ifndef fv_booted; .set fv_booted,1; la x1, fv_bad; csrw mtvec,x1; csrci 0x7c0,1; .endif;/' \
    -e 's/fence; ebreak; 1: j 1b;/fence; csrsi 0x7c0,1; ebreak; fv_bad: csrsi 0x7c0,1; .word 0;/' "$H/model_test.h" > model_test.h
grep -q 'csrci 0x7c0' model_test.h
sha256sum "$A"/env/*.h "$H"/link.ld "$H"/model_test.h > inputs.sha256
# Harvard DUT. The stock handler dereferences a table in .text and
# incurs a second load fault. Relocate only the table and its address.
mkdir env
cp "$A"/env/*.h env/
python3 - <<'PY'
from pathlib import Path
p = Path('env/arch_test.h')
s = p.read_text()
i = s.index('        auipc   T3, 0                   // shortcut for LA(clrint_')
j = s.index('        add     T3, T3, T2', i)
s = s[:i] + r'        la T3, clrint_\__MODE__\()tbl' + '\n' + s[j:]
i = s.index('        .align 3', i)
j = s.index(r'\__MODE__\()clr_Msw_int:',i)
p.write_text(s[:i] + '        .pushsection .data.dispatch,"aw"\n' + s[i:j] + '        .popsection\n' + s[j:])
PY
sha256sum env/*.h model_test.h >> inputs.sha256
for suite in ${2:-privilege I M}; do
    sources=("$A"/rv32i_m/$suite/src/*.S)
    if [ "$suite" = split ]; then
        sources=("$HOME"/fv2_tools/act_split/I/*/*.S)
        cp "$HOME"/fv2_tools/act_split/{not_run.txt,spike.sha256} .
    fi
    for src in "${sources[@]}"; do
        t=$(basename "$src" .S)
        d=$suite/$t
        mkdir -p "$d"
        sha256sum "$src" >> inputs.sha256
        opt=()
        if [ "$suite" = privilege ]; then opt=(-Drvtest_mtrap_routine=True -Ienv); fi
        ref=$HOME/fv2_tools/act_build/$d
        if [ "$suite" = split ]; then ref=$(dirname "$src"); fi
        if [ -s "$ref/spike.sig" ] && [ "$(cat "$ref/spike.exit")" = 0 ]; then
            sha256sum "$ref/spike.sig" >> inputs.sha256
            cp "$ref/spike.sig" "$d/"
        fi
        riscv64-unknown-elf-gcc -march=rv32im_zicsr -mabi=ilp32 -nostdlib -nostartfiles -static \
            -T "$H/link.ld" -I. "${opt[@]}" -I"$A/env" -DXLEN=32 -DTEST_CASE_1=True \
            -o "$d/dut.elf" "$src" > "$d/build.log" 2>&1 || continue
        riscv64-unknown-elf-objcopy -O binary -j .text "$d/dut.elf" "$d/imem.bin"
        riscv64-unknown-elf-objcopy -O binary -j .data -j .tohost "$d/dut.elf" "$d/dmem.bin"
        riscv64-unknown-elf-nm "$d/dut.elf" > "$d/nm"
        riscv64-unknown-elf-objdump -d "$d/dut.elf" > "$d/disasm"
        grep -q 7c00f073 "$d/disasm"
    done
done
