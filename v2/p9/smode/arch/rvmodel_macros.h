// Start and end of a test, the same program for the core and for Spike. The two CSR writes switch the traps of H2T and its S-mode on;
// Spike has neither CSR, takes an illegal-instruction trap and goes on at the next label. The last trap makes both leave in the same state.
#ifndef RVMODEL_MACROS_H
#define RVMODEL_MACROS_H
#define STANDARD_SM_SUPPORTED
#define RVMODEL_DATA_SECTION .pushsection .tohost,"aw",@progbits; .balign 8; .global tohost; tohost: .dword 0; .balign 8; .global fromhost; fromhost: .dword 0; .popsection
#define RVMODEL_BOOT la t0, 71f; csrw mtvec, t0; csrwi 0x7c0, 0; .balign 4; 71: la t0, 72f; csrw mtvec, t0; csrwi 0x7c1, 2; .balign 4; \
    72: la t0, 73f; csrw mtvec, t0; .word 0; .balign 4; 73: csrw mtval, x0; li t0, 0x1888; csrc mstatus, t0;
#define RVMODEL_HALT_PASS li x1, 1; la t0, tohost; 74: sw x1, 0(t0); sw x0, 4(t0); j 74b;
#define RVMODEL_HALT_FAIL li x1, 3; la t0, tohost; 75: sw x1, 0(t0); sw x0, 4(t0); j 75b;
#define RVMODEL_IO_WRITE_STR(_R1, _R2, _R3, _STR_PTR)
#define RVMODEL_ACCESS_FAULT_ADDRESS 0x00000000
#define RVMODEL_INTERRUPT_LATENCY 100
#define RVMODEL_TIMER_INT_SOON_DELAY 1000
#endif
