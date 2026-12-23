/* H2T map (h2t_arch 2). Constants are in DMEM: the data port cannot read IMEM. `result` is the first word of DMEM. */
ENTRY(_start)
MEMORY { IMEM (rx) : ORIGIN = 0x00000000, LENGTH = 16K
         DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 16K }
SECTIONS {
  .text : { KEEP(*(.text.start)) *(.text*) } > IMEM
  .data : { KEEP(*(.result)) *(.rodata*) *(.srodata*) *(.data*) *(.sdata*) . = ALIGN(4); } > DMEM
  .bss (NOLOAD) : { __bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); __bss_end = .; } > DMEM
  __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
  ASSERT(__bss_end + 512 <= __stack_top, "DMEM overflow")
}
