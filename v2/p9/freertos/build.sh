#!/bin/bash
# build.sh <this folder> <rtl copy> <work> : compiles the bench once and one image per case (name|defines|port edit)
set -eu
SRC=$1 RTL=$2 W=$3; K=~/fv2_tools/p9_freertos/FreeRTOS-KernelV11.3.3; PORT=portable/GCC/RISC-V
rm -rf "$W"; mkdir -p "$W/rtl"; cp "$RTL"/* "$W/rtl/"; cp "$SRC/tb_rtos.sv" "$W/rtl/"; cd "$W"
(cd rtl && verilator --binary --timing -O3 --x-assign fast -CFLAGS '-O3 -march=native' -MAKEFLAGS 'OPT_FAST=-O3 OPT_SLOW=-O1' --top-module tb_rtos -Wno-fatal -Wno-lint --Mdir ../obj -j 12 -o ../sim $(cat files.f) tb_rtos.sv) > verilate.log 2>&1 || { grep -E "%Error|error" verilate.log | head; exit 1; }
CC="riscv64-unknown-elf-gcc -march=rv32im_zicsr -mabi=ilp32 -Os -ffreestanding -nostdlib -nostartfiles -ffunction-sections -fdata-sections -Wall -Wextra"
while IFS='|' read -r name defs edit; do
  d=case_$name; mkdir -p $d/port; cp $K/$PORT/*.[chS] $K/$PORT/chip_specific_extensions/RISCV_MTIME_CLINT_no_extensions/*.h $d/port/
  if [ -n "$edit" ]; then sed -i -E "$edit" $d/port/portContext.h; diff $K/$PORT/portContext.h $d/port/portContext.h > $d/port.diff && { echo "edit changed nothing"; exit 1; }; fi
  $CC $defs -I"$SRC" -I"$SRC/include" -I$K/include -I$d/port -T "$SRC/link.ld" -Wl,--gc-sections -Wl,-Map=$d/fw.map -o $d/fw.elf \
     "$SRC/start.S" "$SRC/main.c" $d/port/port.c $d/port/portASM.S $K/{tasks,queue,list,timers}.c $K/portable/MemMang/heap_4.c -lgcc 2> $d/cc.log || { cat $d/cc.log; exit 1; }
  riscv64-unknown-elf-size $d/fw.elf | tail -1
  riscv64-unknown-elf-objcopy -O binary -j .text $d/fw.elf $d/i.bin; riscv64-unknown-elf-objcopy -O binary -j .data $d/fw.elf $d/d.bin
  for x in i d; do python3 -I -c "import sys;b=open(sys.argv[1],'rb').read();b+=bytes(-len(b)%4);print('\n'.join(b[i:i+4][::-1].hex() for i in range(0,len(b),4)))" $d/$x.bin > $d/$x.hex; done
done < <(tr -d '\r')
( cd $K && sha256sum tasks.c queue.c list.c timers.c portable/MemMang/heap_4.c $PORT/port.c $PORT/portASM.S $PORT/portContext.h ) > kernel.sha256
