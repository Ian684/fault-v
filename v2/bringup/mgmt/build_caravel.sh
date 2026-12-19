#!/usr/bin/env bash
# Compile and link main.c against the Caravel management SoC firmware tree (vexriscv), as cpu_type.mak does.
# usage: build_caravel.sh <caravel_mgmt_soc_litex>/verilog/dv <out_dir> <image.h dir> <tag>
# main.c is built with -Wall -Wextra -Werror; the upstream headers are -isystem (they warn on their own).
set -euo pipefail
F=$1; O=$2; I=$3; T=$4; M=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$O"
ARCH="-march=rv32i_zicsr -mabi=ilp32"
CF="$ARCH -D__vexriscv__ -Os -ffreestanding -ffunction-sections -fdata-sections \
 -isystem $F/firmware -isystem $F/firmware/APIs -isystem $F/generated -isystem $F"
riscv64-unknown-elf-gcc $CF -Wall -Wextra -Werror -I"$I" -c "$M/main.c" -o "$O/main_$T.o"
riscv64-unknown-elf-gcc $CF -w -c "$F/firmware/crt0_vex.S" -o "$O/crt0_vex.o"
riscv64-unknown-elf-gcc $CF -w -c "$F/firmware/isr.c" -o "$O/isr.o"
riscv64-unknown-elf-gcc $ARCH -nostartfiles -nostdlib -Wl,--gc-sections -Wl,--no-warn-rwx-segments \
  -Wl,-Map="$O/fw_$T.map" -T "$F/firmware/sections.lds" "$O/crt0_vex.o" "$O/isr.o" "$O/main_$T.o" -lgcc -o "$O/fw_$T.elf"
riscv64-unknown-elf-objcopy -O binary "$O/fw_$T.elf" "$O/fw_$T.bin"
riscv64-unknown-elf-size -A "$O/fw_$T.elf" | grep -E "^\.(text|rodata|data|bss) "
grep -E "_ebss = |_fstack = " "$O/fw_$T.map" | tr -s ' '
