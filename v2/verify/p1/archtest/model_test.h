// P1 riscv-arch-test (3.9.1 legacy suite) model header for Fault-V H2 and for Spike.
// DUT: code at 0x0 (IMEM), data/signature at 0x1000_0000. Spike: code 0x8000_0000, data 0x8000_4000 (Spike has its UART at 0x1000_0000).
// Only the halt differs: DUT stops on EBREAK (H2 halt cause 9); Spike stops through tohost.
#ifndef _FV2_MODEL_TEST_H
#define _FV2_MODEL_TEST_H
#define RVMODEL_DATA_SECTION \
  .pushsection .tohost,"aw",@progbits; .align 8; .global tohost; tohost: .word 0; .word 0; \
  .align 8; .global fromhost; fromhost: .word 0; .word 0; .popsection;
#ifdef FV2_SPIKE
#define RVMODEL_HALT  fence; li x1, 1; la x2, tohost; 1: sw x1, 0(x2); j 1b;
#else
#define RVMODEL_HALT  fence; ebreak; 1: j 1b;
#endif
#define RVMODEL_BOOT
#define RVMODEL_DATA_BEGIN RVMODEL_DATA_SECTION .align 4; .global begin_signature; begin_signature:
#define RVMODEL_DATA_END   .align 4; .global end_signature; end_signature:
#define RVMODEL_IO_INIT
#define RVMODEL_IO_WRITE_STR(_R, _STR)
#define RVMODEL_IO_CHECK()
#define RVMODEL_IO_ASSERT_GPR_EQ(_S, _R, _I)
#define RVMODEL_IO_ASSERT_SFPR_EQ(_F, _R, _I)
#define RVMODEL_IO_ASSERT_DFPR_EQ(_D, _R, _I)
#define RVMODEL_SET_MSW_INT
#define RVMODEL_CLEAR_MSW_INT
#define RVMODEL_CLEAR_MTIMER_INT
#define RVMODEL_CLEAR_MEXT_INT
#endif
