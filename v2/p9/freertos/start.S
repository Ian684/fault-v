/* Start-up: stack, .bss, mtvec to the FreeRTOS handler, trap mode on (mfvhalt = 0), main. */
    .section .text.start
    .globl _start
_start:
    la sp, __stack_top
    la t0, __bss_start
    la t1, __bss_end
1:  bgeu t0, t1, 2f
    sw zero, 0(t0)
    addi t0, t0, 4
    j 1b
2:  la t0, freertos_risc_v_trap_handler
    csrw mtvec, t0
    csrci 0x7C0, 1
    call main
    .globl stop
stop:                         /* halt as an H2 program does */
    csrsi 0x7C0, 1
    ebreak
    j stop

/* Register check: every register the port must keep holds base + number, forever. Adapted idea of FreeRTOS' RegTest. */
    .macro regtest name base counter do_yield
    .text
    .globl \name
\name:
    .irp n,1,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    li x\n, \base + \n
    .endr
1:
    .if \do_yield
    ecall
    .endif
    .irp n,1,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    addi x\n, x\n, -(\base + \n)
    bnez x\n, 9f
    li x\n, \base + \n
    .endr
    la x5, \counter
    lw x6, 0(x5)
    addi x6, x6, 1
    sw x6, 0(x5)
    li x5, \base + 5
    li x6, \base + 6
    j 1b
9:  la x5, regfail
    li x6, \base
    sw x6, 0(x5)
    j 9b
    .endm
    regtest regtest1 0x100 regcount1 0
    regtest regtest2 0x500 regcount2 1
