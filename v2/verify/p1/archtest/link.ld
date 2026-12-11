OUTPUT_ARCH("riscv")
ENTRY(rvtest_entry_point)
MEMORY { IMEM (rx) : ORIGIN = 0x0, LENGTH = 0x4000  DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 0x4000 }
SECTIONS {
  .text : { *(.text.init) *(.text*) } > IMEM
  .data : { *(.data*) *(.rodata*) *(.sdata*) *(.bss*) *(.sbss*) } > DMEM
  .tohost : { *(.tohost) } > DMEM
}
