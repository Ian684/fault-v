/* Register-only self-test. s0 is the completed mask, s1 the expected mcause.
 * The handler owns t3-t6. All other registers survive MRET. */
.section .text
.globl _start
_start:
    li s0, 0
    li s2, 0x20002000
    lw zero, 0(s2)              /* host start token */
    la t0, trap
    csrw mtvec, t0
    csrci 0x7c0, 1
    li s3, 0x02004000           /* mtimecmp */
    li s4, 0x02000000           /* msip */
    li s5, 0x0c200004           /* claim / complete */
    li s6, 0x20001400           /* sequencer command */

    li s1, 0x80000007
    li t0, -1
    sw t0, 0(s3)
    sw zero, 4(s3)
    li t0, 0x0200bff8
    lw t1, 0(t0)
    addi t1, t1, 512
    sw t1, 0(s3)
    li t0, 0x808               /* MEIE, MSIE */
#if !NEGATIVE
    ori t0, t0, 0x80           /* MTIE */
#endif
    csrw mie, t0
    csrsi mstatus, 8
    li a0, 1
    call wait_mask

    li s1, 0x80000003
    li t0, 1
    sw t0, 0(s4)
    li a0, 3
    call wait_mask

    li s1, 0x8000000b
    li t0, 0x0c000004
    li t1, 1
    sw t1, 0(t0)               /* priority 1 > reset threshold 0 */
    li t0, 0x0c002000
    li t1, 2
    sw t1, 0(t0)               /* enable source 1 only */
    sw zero, 0(s6)             /* EPOCH */
    li a0, 7
    call wait_mask
    lw t0, 0x4c0(s6)
    bnez t0, fail
    li a1, 0x600d0000
    j finish

wait_mask:
    li t2, 1024
1:  beq s0, a0, 2f
    addi t2, t2, -1
    bnez t2, 1b
    j fail
2:  ret

.balign 4
trap:
    csrr t3, mcause
    bne t3, s1, fail
    andi t3, t3, 15
    li t4, 7
    beq t3, t4, timer
    li t4, 3
    beq t3, t4, software
    lw t3, 0(s5)
    beqz t3, resume            /* stale MEIP, no completion */
    li t4, 1
    bne t3, t4, fail
    li t5, 3
    bne s0, t5, fail
    lw t6, 0x4c0(s6)
    bne t6, t4, fail           /* done only */
    sw t4, 0x10(s6)            /* drop level before complete */
    sw t3, 0(s5)
    ori s0, s0, 4
resume:
    mret
timer:
    bnez s0, fail
    li t4, -1
    sw t4, 4(s3)
    ori s0, s0, 1
    mret
software:
    li t4, 1
    bne s0, t4, fail
    sw zero, 0(s4)
    ori s0, s0, 2
    mret
fail:
    li a1, 0xbad00000
finish:
    csrci mstatus, 8
    csrsi 0x7c0, 1
    or a1, a1, s0
    sw a1, 8(s2)
    ebreak
