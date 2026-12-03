#!/bin/bash
# build.sh <outdir> <MODE_STREAM|MODE_DENSE> <march> [src]   (expects model_fw.h, x_stream.c[, model_b1.h] in <outdir>)
set -e
o=$1; mode=$2; march=${3:-rv32i}; src=${4:-fv2_fw.c}; extra=${5:-}; tag=${src%.c}${extra:+_plain}; here=$(cd "$(dirname "$0")" && pwd)
CC=riscv64-unknown-elf-gcc
$CC -march=$march -mabi=ilp32 -O2 -Wall -Werror -ffreestanding -nostdlib -nostartfiles -fno-builtin -D$mode $extra \
    -I"$o" -T "$here/link.ld" "$here/crt0.S" "$here/$src" "$o/x_stream.c" -lgcc -o "$o/${tag}_$mode.elf"
riscv64-unknown-elf-objcopy -O binary -j .text "$o/${tag}_$mode.elf" "$o/${tag}_$mode.imem.bin"
riscv64-unknown-elf-objcopy -O binary -j .data "$o/${tag}_$mode.elf" "$o/${tag}_$mode.dmem.bin"
riscv64-unknown-elf-size "$o/${tag}_$mode.elf"
riscv64-unknown-elf-nm "$o/${tag}_$mode.elf" | grep -E " g_out$| __bss_end$| __bss_start$"
