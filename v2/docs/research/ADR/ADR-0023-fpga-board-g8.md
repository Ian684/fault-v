# ADR-0023: FPGA board boundary, CPU request slice and frequency sweep (G8: E36–E40)

- **Date:** 2026-12-05
- **Status:** ACCEPTED. Board evidence (E36, E38–E40) measured on the PYNQ-Z2 on 2026-12-05 (§7, §8).

## 1. Fixed build identity

| Item | Value |
|---|---|
| Part / board | xc7z020clg400-1, PYNQ-Z2 |
| Tool | Vivado 2022.2 (synth + impl, 2 jobs) |
| PS | PS7 from the 1.0 demo `ps_preset.tcl` (copied unchanged to `fpga/g8_board/`) |
| Clock | FCLK0 is the only PL clock; requested 50 / 75 / 100 MHz give actual 50 / 76.923 / 100 MHz (the build records both) |
| Constraints | `fpga/g8_board/pynq_z2_g8.xdc`: btn_reset D19, LEDs R14/P14/N16/M14, uart_tx W14, all asynchronous and declared false paths |
| Script | `fpga/g8_board/build.tcl <tag> <MHz> <core> [K:V…]`, one Vivado per working directory |
| Manifest | `out/<tag>/sources.list` + `sources.sha256` (written by `collect.py` right after the build), bit/hwh sha256, `build.json` |

Every candidate uses the same boundary: PS7 → M_AXI_GP0 → AXI interconnect (1 master) → module reference `fv2_board_payload` (Verilog shell) → `fv2_board_impl` (SV) at 0x43C0_0000 / 64 KiB. The only difference between candidates is the generics on that one cell (`V1SOC`, `CPU_REQ_REG`, `CAND_ID`).

## 2. AXI-Lite wrapper `rtl/board/fv2_board_impl.sv`

- Never stalls the bus. A write that cannot be accepted (input FIFO full, boot port while the SoC runs) is dropped and sets a sticky bit.
- Boot through BOOT_ADDR/BOOT_DATA only while the SoC is held in reset; out-of-range addresses and boot timeouts set `boot_err`.
- Input FIFO: 512 words. Output FIFO: 256 × {cycle stamp, data}.
- Hardware receipts: CRC-32 (zlib, LSB-first) and count of every word the SoC emitted, words consumed and pushed, a 64-bit cycle counter, sequencer-busy cycles.
- Identity registers: ID 0xF2B0_0100, CAND, PARAMS (all hardware generics, including CPU_REQ_REG at bit 12).
- The register map is in the header of the file and in G08_REPORT §2.

`verify/board/tb_board.sv` drives the wrapper with a randomised AXI master (random ordering and stalls), boots through the registers, includes a negative boot test (address 0x3000_0000 must set `boot_err`), streams the input and checks every receipt. It runs through the same `verify/soc/run_soc.py` oracle comparison as the SoC testbench (`--tb=board`).

## 3. CPU request slice (`CPU_REQ_REG`)

**Problem.** G7 found that no configuration meets 10 ns because of the 1.0 CPU→memory path. Routed C02 (K2) at 76.9 MHz fails by −1.02 ns: CPU ALU output → address decode → arbiter → DMEM WEA, 18 logic levels.

**Decision.** Add `parameter bit CPU_REQ_REG = 0` to `fault_v_soc`. When set, a one-entry register slice sits between the CPU data port and the SoC. This is safe because the CPU has at most one outstanding data access.

**Lock flags.** The first version of the slice (K3a) still failed 76.9 MHz by −1.038 ns. The CPU lock check (`cpu_locked`: is the address inside a region that DMA or the accelerator is using) compares the registered address against `dma_count`-based bounds, with carry chains on the critical path.

The second version computes the two region-membership flags (`lk_dma_q`, `lk_acc_q`) when the request is captured. Only the live `dma_busy` / `acc_busy` bits are applied each cycle.

This is exact. The region bounds (`dma_a`, `dma_dst`, `dma_count`, `acc_*`) are job registers written only by CPU configuration writes. While a request sits in the slice, the CPU cannot issue another write, so the bounds cannot change between capture and use.

**Default.** The default stays 0, so the 1.0 testbenches and every G7 result are unchanged.

**Result of the second version.** K3 at 76.9 MHz failed by −0.056 ns on 2 endpoints. The path starts with the CPU target decode (3 LUT levels) in front of the arbiter.

**Target decode (`CPU_REQ_DEC`, needs `CPU_REQ_REG`).** The io/seq/sio/dma/acc hit flags are also computed when the request is captured (`hits_q`). They are functions of the registered address only, so this is exact. K4 (REG + DEC) meets 76.9 MHz with WNS +0.302 ns.

**Identity.** PARAMS bit 31 reports DEC. That bit is the top bit of the former 8-bit SEQ_W field, which is always 0 for W < 128, so bitstreams built before the change read DEC = 0 correctly.

**Verification of DEC:**
- 1.0 regression with REG = DEC = 1 (`design_soc2rd_copy`): all PASS, and the stream CSVs are byte-identical to the REG-only copy.
- Mutant g12 (decode refreshed only on writes) is detected by `tb_asic_boot` (C self-check fault) and by `tb_asic_streams` mode 0 case 105.
- SoC and board simulations: every hop is exact, with the same cycles as K3.

**Verification of the slice:**
- **1.0 regression with CPU_REQ_REG = 1** (`baseline_repro/design_soc2r_copy`): boot, 744 stream runs, loader priority, arbiter, SRAM banks. All functional checks PASS; cycle counts differ, as expected.
- **1.0 regression with the default:** CSVs are byte-identical to G7.
- **Mutant g11** (lock flags forced to 0) is detected by `tb_asic_streams` mode 0 case 108 (halt cause 9 instead of 6).
- **SoC and board simulations** (speech flat, fault9 GAP; `-DBUSY_TOUCH` included): every hop is exact. The cost is +3.2% cycles per hop on fault9 (board testbench 35,681 vs 34,591) and +4.8% on speech BUSY_TOUCH.

## 4. Candidates and sweep (E36, E37)

| Tag | Hardware |
|---|---|
| K1 | 1.0 SoC (`final/design/rtl`, V1SOC=1); build-only baseline: no 2.0 firmware runs on it |
| K2 | C02, the G7 default |
| K3 | C02 + CPU_REQ_REG=1 (slice with lock flags) |
| K4 | C02 + CPU_REQ_REG=1 + CPU_REQ_DEC=1 |
| K3a | superseded first slice; kept as a negative result |

**Rebuilds.** `*_preDEC` rows were built from the sources before `CPU_REQ_DEC` was added (the wrapper's PARAMS packing changed too). Their recorded source hashes remain valid as history. K1/K2/K3 at 50 MHz were rebuilt from the committed sources, and only those rebuilt bitstreams are bundled for the board.

**100 MHz is not met.** The best result is K4 at −1.588 ns. The remaining path:
- starts at the wrapper's `run` register, since the SoC reset is a combinational function of it;
- then runs through the accelerator/arbiter grant → bank address → WEA, 10 levels.

Next cuts, not taken in G8:
- register the SoC reset in the wrapper; this changes the shared boundary, so every candidate must be rebuilt;
- pipeline the 1.0 arbiter grant.

| Build | MHz (actual) | WNS | TNS | WHS | DRC err | Unconstr. | LUT / FF / BRAM / DSP | Max util % | Sources | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| K1_50 | 50.000 | +0.944 | 0.000 | +0.025 | 0 | 0 | 5,785 / 3,207 / 9 / 9 | 10.87 | current | **PASS** |
| K1_75 | 76.923 | -4.639 | -897.026 | +0.050 | 0 | 0 | 5,998 / 3,220 / 9 / 9 | 11.27 | lost (see note) | FAIL |
| K1_100 | 100.000 | -6.991 | -5101.152 | +0.010 | 0 | 0 | 6,142 / 3,211 / 9 / 9 | 11.55 | lost (see note) | FAIL |
| K2_50 | 50.000 | +0.718 | 0.000 | +0.015 | 0 | 0 | 10,854 / 5,909 / 14 / 25 | 20.40 | current | **PASS** |
| K2_75 | 76.923 | -1.020 | -47.802 | +0.052 | 0 | 0 | 11,083 / 5,910 / 14 / 25 | 20.83 | lost (see note) | FAIL |
| K2_100 | 100.000 | -4.728 | -3089.103 | +0.022 | 0 | 0 | 11,361 / 5,925 / 14 / 25 | 21.36 | lost (see note) | FAIL |
| K3_50 | 50.000 | +1.275 | 0.000 | +0.030 | 0 | 0 | 10,879 / 5,975 / 14 / 25 | 20.45 | current | **PASS** |
| K3_75 | 76.923 | -0.056 | -0.098 | +0.016 | 0 | 0 | 10,928 / 5,976 / 14 / 25 | 20.54 | lost (see note) | FAIL |
| K3_100 | 100.000 | -2.889 | -1059.584 | +0.043 | 0 | 0 | 11,197 / 6,033 / 14 / 25 | 21.05 | lost (see note) | FAIL |
| K4_50 | 50.000 | +3.874 | 0.000 | +0.023 | 0 | 0 | 10,706 / 5,981 / 14 / 25 | 20.12 | current | **PASS** |
| K4_75 | 76.923 | +0.302 | 0.000 | +0.036 | 0 | 0 | 10,743 / 5,996 / 14 / 25 | 20.19 | current | **PASS** |
| K4_100 | 100.000 | -1.588 | -261.931 | +0.018 | 0 | 0 | 11,110 / 6,038 / 14 / 25 | 20.88 | current | FAIL |
| K3a_50 | 50.000 | +0.528 | 0.000 | +0.017 | 0 | 0 | 10,870 / 5,976 / 14 / 25 | 20.43 | lost (see note) | **PASS** |
| K3a_75 | 76.923 | -1.038 | -44.991 | +0.027 | 0 | 0 | 11,110 / 6,019 / 14 / 25 | 20.88 | lost (see note) | FAIL |
| K1_50_preDEC | 50.000 | +0.944 | 0.000 | +0.025 | 0 | 0 | 5,785 / 3,207 / 9 / 9 | 10.87 | lost (see note) | **PASS** |
| K2_50_preDEC | 50.000 | +0.718 | 0.000 | +0.015 | 0 | 0 | 10,854 / 5,909 / 14 / 25 | 20.40 | lost (see note) | **PASS** |
| K3_50_preDEC | 50.000 | +1.275 | 0.000 | +0.030 | 0 | 0 | 10,879 / 5,975 / 14 / 25 | 20.45 | lost (see note) | **PASS** |

The pass rule is: WNS ≥ 0, WHS ≥ 0, TNS = THS = 0, DRC errors = 0, unconstrained endpoints = 0 (only the declared asynchronous false paths), every resource ≤ 90%. `collect.py` applies it; `out/sweep_raw.csv` holds every row.

**Slack at 50 MHz says nothing about fmax.** Vivado stops optimising once timing is met. Only the 75/100 MHz rows measure the frequency limit.

## 5. Board flow (E38–E40)

**PC side.**
- `verify/board/make_bundle.py` packs one bundle per job: bit, hwh, imem/dmem/scratch images, int8 stream, host program and job.
- The images come from the same `run_soc.py --prepare-only` path as the simulations.
- It refuses builds that did not pass, and images whose hardware parameters differ from the bitstream generics.
- The manifest goes to the bundle and to `evidence/g8/bundles/`.

**Board side.**
- `verify/board/fv2_host.py` runs on the PYNQ as root (/dev/mem, pynq.Overlay).
- Each segment starts from a reset and a boot, then streams with flow control, drains, and records raw words and hardware receipts as JSON lines.
- It records fclk0, the board hostname and the PL ID / CAND / PARAMS registers.

**Verification.** `verify/board/verify_receipts.py` runs on the PC and trusts nothing from the board:
- recomputes every window's logits and class with `reference/oracle.py` from the raw stream;
- compares the host CRC, hardware CRC, count and consumed receipts;
- checks the identities, clock and candidate;
- counts replays separately from distinct windows.

**Who runs it.** `verify/board/board_run.ps1` can be run by the human, who types the SSH and sudo passwords. For the G8 runs the user instead installed a dedicated SSH key and a temporary `NOPASSWD: /usr/bin/python3` sudo rule on the board, and the agent ran `board_run.ps1 -Key` non-interactively. The agent never entered a password. The two board settings are to be removed after G8.

**Register access.** The host accesses registers only through a numpy uint32 view of `/dev/mem` (the pynq.MMIO mechanism), and each run starts with an MMIO self-check (one write must be exactly one FIFO push). See §8.

**Self-tests (SIM, not evidence).**
- `test_verify_receipts.py`: faithful receipts PASS; a changed logit, a changed class, a changed hardware CRC, a dropped hop, a wrong bit identity and a missing end record each FAIL.
- `test_host_dryrun.py` (behavioural register model): the clean run PASSes, an injected output overflow FAILs, `--repeat=2` counts replays correctly, and an injected 5-push write FAILs the MMIO self-check.

**Held-out data.**
- Stream: `data/derived/board/speech_test_12000.npy`, the G1 test split unsealed under ADR-0014 for exactness only. 12,000 hops of 256 samples from 376 clips and 27 speakers, played in file order with no repeats.
- Board exactness here is bit-exactness against the oracle. It is not a new accuracy measurement on the test set.

## 6. Tool issue: IP-integrator start failures

Vivado 2022.2 intermittently fails to open the block-design flow: "Failed to load feature 'ipintegrator'", xgui `init.tcl` errors, and "configure_noc.tcl: Illegal byte sequence".

This happened when a BD build started while an xsim run was active or right after a Vivado process was killed.

The fix is to run builds strictly one after another (`fpga/g8_board/queue.sh`) and not to overlap xsim with a build start. The failed-start logs are kept in `fpga/g8_board/failed_starts/`, and the affected tags were rebuilt from scratch.

**Source manifests.** A no-argument `collect.py` run at 17:23 re-hashed the then-current tree for every tag. The 11 builds made before `CPU_REQ_DEC` therefore lost their build-time source hashes. They are marked `SOURCES_SHA256_INVALID.txt` with a null hash in `build.json`; their bit/hwh hashes and reports are build-time. `collect.py` now writes the manifest only once.

**Another failure mode.** After the stray scratch xsim was stopped, one more start failure occurred: Vivado reported "couldn't read file … bd.tcl: invalid argument" on an install file that reads normally. The overlap rule is therefore necessary but not sufficient. The cause is not known; retrying with a clean working directory succeeded.

## 7. Consequences

- E37 is decided by the sweep table above (75 MHz met by K4 only; 100 MHz not met).
- E36: K2_50, K3_50 and K4_75 were validated on the same PYNQ-Z2, 12,000 held-out windows each, with 0 logit and 0 class mismatches.
- E38/E40: every passing run is checked window by window against the oracle on the PC, with CRC/count/consumed/identity receipts. No simulation is counted.
- E39: a 30-minute K4_75 stress run (1,801.8 s, 710 reset-boot-stream segments, 1,420,000 windows of which 12,000 distinct and 1,408,000 replays, 0 mismatches) and the v1.0 demo live stress (20/20 passed).
- Board-side cycles per hop (~59.8k at 50 MHz, ~91.2k at 76.9 MHz, both ~1.2 ms) are bounded by the Python host feeding the FIFO. They are not accelerator throughput and are not reported as performance.
- The board has no RTC; receipt `time` fields are wrong (2026-09) and the PC-side UTC stamps in the file names are authoritative.

## 8. Board bring-up failure: multi-beat MMIO writes

The first K4_75 run (20261205T121152Z) FAILED: 27 of 12,000 windows correct, and every segment showed hop 2000 plus CRC/count/consumed mismatches. The cause was in the host program, not the RTL:

- `fv2_host.py` wrote registers with `struct.pack_into` on the `/dev/mem` mmap. On the Zynq this is a memcpy, and one 4-byte store became 5 AXI writes. Measured on the board with `mmio_diag_20261205.py`: one struct write gave IN_PUSHED 5, one numpy uint32 write gave +1.
- The wrapper ignores WSTRB, so every partial write was taken as a full FIFO push. The receipts show it: the host sent 25,664 words and the hardware pushed 128,320 (5x).
- Neither the dry run (it replaces the whole `PL` class) nor the simulations (they start at the AXI port) exercise the Python-to-`/dev/mem` path, so the self-tests could not catch it.

Fix: numpy uint32 register access, an MMIO self-check in the host, the verifier rejecting receipts without a passing self-check, and an injected 5-push case in both self-tests. The three bundles were remade; only the `fv2_host.py` hash changed (bit, hwh, images and stream are byte-identical). The old bundles are kept as `*_host1_struct_mmio`, and the failed receipts and summary are kept in the evidence.

Open hardware point: the wrapper should either honour WSTRB or flag partial writes on push/boot registers as a sticky error. That change needs a rebuild and is left for a later gate; it does not affect the G8 results, where every access is a full 32-bit write and the self-check proves it.
