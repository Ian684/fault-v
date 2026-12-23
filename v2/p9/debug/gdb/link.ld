ENTRY(_start)
MEMORY { IMEM (rx) : ORIGIN = 0, LENGTH = 16K  DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 12K }
SECTIONS {
    .text : { *(.init) *(.text*) } > IMEM
    .data : { *(.rodata*) *(.srodata*) *(.data*) *(.sdata*) } > DMEM
    .bss (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) } > DMEM
    __stack = ORIGIN(DMEM) + LENGTH(DMEM);
}
