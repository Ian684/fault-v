    .section .init
    .globl _start
_start:
    la   sp, __stack
    la   t0, trap
    csrw mtvec, t0
    csrwi 0x7c0, 0
    call main
trap:
    j    trap
