/* Fault-V 1.0 SoC startup: stack at top of DMEM, call main, EBREAK halts the CPU (halt cause 9). */
    .section .text.start
    .globl _start
_start:
    li sp, 0x10004000
    call main
    ebreak
1:  j 1b
