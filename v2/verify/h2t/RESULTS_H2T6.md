# H2T-6 PL wrapper simulation

**SIM only. No BOARD_MEASURED result.** The exact H2T5_K4_62 configuration reproduces both G8 board traces and passes the IRQ test. It cannot run the B9 certified head. B9 succeeds in a separate simulation with certificate hardware enabled.

## Results

Cycles are the final AXI counter read in `tb_board.sv`. The bench continues polling and draining after the last output. In the paired rows H2 and H2T agree on every (timestamp, word), CRC and final cycle count. The G8 rows use the archived H2 logs directly. All successful inference runs also passed the independent window oracle.

| Case | Hardware | Hops or word | OUT_CRC | END cycles | Result |
|---|---|---:|---|---:|---|
| g8d_bsp | K4 | 4 | dc4fc379 | 88,784 | PASS, 48 words |
| g8d_f9 | K4 | 8 | 806c202e | 289,369 | PASS, 88 words |
| c08 | K4, paired | 12 | 380d3327 | 261,089 | PASS, 144 words |
| b9 | K4 | 0 | 00000000 | 3,468 | FAIL, store access halt 7 |
| c08_cert | C08 settings, paired | 12 | 380d3327 | 258,627 | PASS, 144 words |
| b9_cert | K4 + class certificates, paired | 12 | 45b46a8e | 668,399 | PASS, 204 words |
| irq | K4 | 600d0007 | 448ff8b0 | 1,236 | PASS, EBREAK 9 |
| masked | K4, MTIE clear | bad00000 | 8bc84091 | 18,757 | FAIL as intended, EBREAK 9 |

* The C08 workload uses ALWAYS_FULL firmware. K4 gives the same logits/classes with both CPU request stages enabled and certificates disabled. Its END is 2,557 above 258,532. With the original `run.py soc` parameters (both stages off, SEQ_CERT and SEQ_CSCHEME 1), the last word is stamped 258,531. END is 95 above the SoC reference.
* B9 uses `run.py cert` / `benchmarks/g10/run_g10.py`, `fv2c_cert1.py` and `-DSTAMP -DCERT_HEAD`. K4 defaults to SEQ_CERT=0. The firmware writes 0x20001408 and 0x2000140C at boot (`runtime/fw2/fv2_main.c`, certw). `rtl/h2t/fv2_mmio.sv` only accepts these ports with CERT_EN. K4 halted before any output, with IN_CONSUMED 64 of 576 sent. There is no valid K4 B9 CRC or latency. Enabling SEQ_CERT=SEQ_CSCHEME=1 gives a last stamp of 668,297 and END 101 above 668,298. All 12 hops certified, so the ten logit slots per hop are 0x80000000 sentinels. The checker verifies the certified bit, sentinels and oracle class. Both 12-hop workloads produced classes 5,2,5,3,9,9,5,5,5,9,5,9.
* The SoC reference counts come from [RESULTS_H2T5.md](RESULTS_H2T5.md). G8 has no archived 12-hop C08 or B9 board result. The paired runs establish those board comparisons using identical boot images for H2 and H2T.

## Inputs and boundary

The runner takes the ordered RTL suffixes from [sources.list](../../fpga/h2t_board/out/H2T5_K4_62/sources.list) and resolves them in this checkout. It compiles the FPGA SRAM model `rtl/fpga/sky130_sram_fpga.sv` and the Verilog payload shell. The unchanged [bench](../board/tb_board.sv) drives the unchanged [implementation](../../rtl/board/fv2_board_impl.sv) directly. A generated top uses hierarchical defparam for the bench's hardwired CAND_ID and unexposed UART divider and certificate scheme. It checks the elaborated values. K4 uses v1_zmmul_p with H2T substitutions, CAND_ID 4, CPU_REQ_REG=CPU_REQ_DEC=1, V1SOC=0 and floor(62,500,000 / 115,200) = 542 per [build_h2t.tcl](../../fpga/h2t_board/build_h2t.tcl) and [builds_summary.txt](../../fpga/h2t_board/builds_summary.txt). Other parameters retain their defaults. The bench clock is 10 ns. This checks functional cycles without PS7, physical FCLK, routed delays or board I/O.

* [g8d_bsp.json](../../evidence/g8/sim/g8d_bsp.json) and [log](../../evidence/g8/sim/g8d_bsp.log) supply speech flat_s1, hop 256, P=1, four hops and no extra firmware flags. The speech stream is `../data/derived/speech_tune_stream.npy` as in [run.py](run.py). The 12-hop runs extend the same prefix.
* [g8d_f9.json](../../evidence/g8/sim/g8d_f9.json) and [log](../../evidence/g8/sim/g8d_f9.log) supply fault9 gap_s2, hop 128, P=1, eight hops and `-DFAST_GAP`. This additional G8 check is distinct from B9. Neither G8 JSON names the stream. [e35_dse.py](../soc/e35_dse.py) references an absent `stream_gap.npy`. The first 1,024 drive-end samples from CWRU B014 load 2, file 187, quantized with the model input scale reproduce all 88 archived timestamped words. Original input byte identity cannot be established from the log alone.

## Reproduction and later IRQ use

From the worktree root in PowerShell, using Vivado 2022.2 and Ubuntu-D under WSL. Each command creates a fresh receipt. The two FAIL rows exit nonzero.

```powershell
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py g8d_bsp
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py g8d_f9
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py c08
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py b9
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py c08_cert
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py b9_cert
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py irq
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py masked
```

[board_irq/start.S](board_irq/start.S) builds with `/usr/bin/riscv64-unknown-elf-gcc` 13.2.0, `-march=rv32im_zicsr -mabi=ilp32`. For a later board run, boot the IRQ receipt's `work_sim/imem.hex` at 0 and zero DMEM and scratch. Release reset and send one zero word to IN_DATA. Read one OUT_DATA word and check HALT cause 9. The bench requests two words to wait for halt, so its synthetic hop count is zero.

The firmware installs mtvec, clears HALT_ON_TRAP, schedules a timer compare, raises MSIP and starts EPOCH with PLIC source 1 enabled. It checks mcause and service order, clears done before completing ID 1 and skips completion on claim 0. No GPIO or UART input is used. It restores halt mode for EBREAK. Low bits 0, 1 and 2 record timer, software and sequencer service. Success is 0x600d0007. Failure is 0xbad00000 OR the completed mask. The masked build omits MTIE and exhausts the 1,024-iteration timer wait. Claim-zero handling is implemented but a zero claim was not forced.

## Receipts

Clean runs at `4d35051` follow. Each directory includes metadata, generated top, simulation arguments and xsim output. IRQ receipts also include the GCC version and bootable IMEM. Generated model images, raw-derived streams and simulator scratch files are excluded from Git.

- [h2t6_b9_20261219T062729Z_5f625e](../../evidence/runs/h2t6_b9_20261219T062729Z_5f625e/meta.json)
- [h2t6_b9_cert_20261219T062700Z_608231](../../evidence/runs/h2t6_b9_cert_20261219T062700Z_608231/meta.json)
- [h2t6_c08_20261219T062653Z_ca6188](../../evidence/runs/h2t6_c08_20261219T062653Z_ca6188/meta.json)
- [h2t6_c08_cert_20261219T062743Z_960575](../../evidence/runs/h2t6_c08_cert_20261219T062743Z_960575/meta.json)
- [h2t6_g8d_bsp_20261219T062621Z_7185b1](../../evidence/runs/h2t6_g8d_bsp_20261219T062621Z_7185b1/meta.json)
- [h2t6_g8d_f9_20261219T062640Z_66b571](../../evidence/runs/h2t6_g8d_f9_20261219T062640Z_66b571/meta.json)
- [h2t6_irq_20261219T062619Z_725d1b](../../evidence/runs/h2t6_irq_20261219T062619Z_725d1b/meta.json)
- [h2t6_masked_20261219T062637Z_cfe135](../../evidence/runs/h2t6_masked_20261219T062637Z_cfe135/meta.json)

### Development runs retained

The initial fault9 attempts passed their own oracles but differed from G8. The tune concatenation (a63a51) gave 709d2612 at 289,273 cycles. Test file 5 (e83ac2) matched only the first hop and gave eee8a88c at 289,399 cycles. Both used the then-current `g8d_f9` command. The equivalents on the committed runner are below. The other development runs repeat the outcomes in the table, including the K4 B9 failure and masked timer control.

```powershell
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py g8d_f9 --f9-stream ../data/derived/f9_tune_stream.npy
../venv/Scripts/python.exe -B v2/verify/h2t/run_board_sim.py g8d_f9 --f9-stream ../data/derived/test_streams/f9_test_5_0.0227505107894.npy
```

- [h2t6_b9_20261219T062205Z_b8d6fd](../../evidence/runs/h2t6_b9_20261219T062205Z_b8d6fd/meta.json)
- [h2t6_b9_cert_20261219T062223Z_01119c](../../evidence/runs/h2t6_b9_cert_20261219T062223Z_01119c/meta.json)
- [h2t6_c08_20261219T062128Z_2eb762](../../evidence/runs/h2t6_c08_20261219T062128Z_2eb762/meta.json)
- [h2t6_c08_cert_20261219T062559Z_bfeb4f](../../evidence/runs/h2t6_c08_cert_20261219T062559Z_bfeb4f/meta.json)
- [h2t6_g8d_bsp_20261219T062042Z_ad7325](../../evidence/runs/h2t6_g8d_bsp_20261219T062042Z_ad7325/meta.json)
- [h2t6_g8d_f9_20261219T062109Z_a63a51](../../evidence/runs/h2t6_g8d_f9_20261219T062109Z_a63a51/meta.json)
- [h2t6_g8d_f9_20261219T062252Z_e83ac2](../../evidence/runs/h2t6_g8d_f9_20261219T062252Z_e83ac2/meta.json)
- [h2t6_g8d_f9_20261219T062540Z_377ec2](../../evidence/runs/h2t6_g8d_f9_20261219T062540Z_377ec2/meta.json)
- [h2t6_irq_20261219T062138Z_084d0e](../../evidence/runs/h2t6_irq_20261219T062138Z_084d0e/meta.json)
- [h2t6_masked_20261219T062154Z_e5a206](../../evidence/runs/h2t6_masked_20261219T062154Z_e5a206/meta.json)

## Claude rerun (2026-12-19, on branch h2t6 a260af9)

All six reproduce Codex's numbers exactly: irq PASS (CRC 448ff8b0, 1,236 cycles, `h2t6_irq_20261219T062950Z_5891be`),
masked FAIL as designed (0xBAD00000, `h2t6_masked_20261219T063004Z_5ad65f`), c08 PASS (380d3327, 261,089,
`h2t6_c08_20261219T063020Z_1925c6`), g8d_bsp PASS (dc4fc379, 88,784, `h2t6_g8d_bsp_20261219T063054Z_894415`),
b9 on K4 FAIL halt cause 7 before output (`h2t6_b9_20261219T063110Z_4ff9b2`), b9_cert PASS (45b46a8e, 668,399,
`h2t6_b9_cert_20261219T063124Z_aa73a9`). The G8 comparison values come from the archived G8 board-SIM logs
(`v2/evidence/g8/sim/g8d_*.json`), not from the BOARD_MEASURED receipts, which used other streams.
The b9 halt on K4 is the h2t_arch §2 item 2 difference (H2 acknowledges +0x408/+0x40C stores on a non-CERT build).
