/* Fault-V 1.0 memory map: IMEM 0x0 (16 KiB, fetch only), DMEM 0x10000000 (16 KiB, data bus). Data-bus reads of
   IMEM are not possible, so ALL read-only data (weights, input stream) is placed in DMEM and loaded by the TB. */
MEMORY { IMEM (rx) : ORIGIN = 0x00000000, LENGTH = 16K
         DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 16K }
SECTIONS {
  .text : { *(.text.start) *(.text*) } > IMEM
  .data : { *(.rodata*) *(.srodata*) *(.data*) *(.sdata*) . = ALIGN(4); } > DMEM
  .bss (NOLOAD) : { __bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); __bss_end = .; } > DMEM
  __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
  ASSERT(__bss_end + 1024 <= __stack_top, "DMEM overflow: need >= 1 KiB for the stack")
}
