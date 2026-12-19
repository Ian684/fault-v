# H2T board target on PYNQ-Z2 at 62.5 MHz: draft, APPROVED by the owner 2026-12-19 -> manifest v2/contracts/fv2-pynq-h2t-k4_62.target.json (ADR-0035; board run PASS 2026-12-19, status APPROVED)

Status: **draft for owner review, 2026-12-19.** Nothing here changes `v2/contracts/`, `v2/scripts/make_target_manifest.py`
or the approved target `fv2-pynq-k4_75` (ecosystem stays pinned to f7272017). A real manifest is written only after the
owner approves, and after the items in "Before a manifest" are done.

## What the target would be

| Item | `fv2-pynq-k4_75` (approved) | Proposed `fv2-pynq-h2t-k4_62` |
|---|---|---|
| Core | v1_zmmul_p (H2) | H2T (`v2/rtl/h2t/`, spec `v2/spec/h2t_arch.md` v0.5.0) |
| ISA | `rv32i_zmmul` + custom-0 | `rv32im_zicsr` + the same custom-0 ops; M and U modes; PMP 16 entries |
| Compiler flags | `-march=rv32i_zmmul -mabi=ilp32` | `-march=rv32im_zicsr -mabi=ilp32` (gcc 13.2.0) |
| Traps | every trap halts (halt_cause) | halt-on-trap at reset (same halts and causes as K4_75); software may switch to trap mode (h2t_arch §3.1) |
| Interrupts | none | CLINT 0x0200_0000, PLIC 0x0C00_0000 (8 sources); MEIP one cycle after PLIC state (v0.5.0) |
| Memory map | abi_v1 | abi_v1 unchanged, plus CLINT, PLIC, UART RX +0x8, GPIO change +0x8, sequencer context words (h2t_arch §2) |
| PL wrapper / AXI registers / boot | `rtl/board/fv2_board_impl.sv` | identical file and register map |
| FCLK0 | 76.92 MHz | 62.50 MHz (1000 MHz / 16) |
| Timing | WNS ≥ 0 at 76.92 | WNS +0.182 / WHS +0.025 ns at 62.5; fails at 66.7 (-0.107), 71.4 (-0.563), 76.9 (-1.153) |
| Resources | (K4_75 build.json) | LUT 15,610 (29.34 %), FF 8,658, BRAM 14, DSP 25; DRC 0 errors |
| Build generics | `CAND_ID:4 CPU_REQ_REG:1 CPU_REQ_DEC:1` (SEQ_CERT 0) | the same (SEQ_CERT 0) |
| Cycle counts | SoC SIM: C08 258,532 | SoC SIM identical in halt mode (`regress_h2t5`); through the PL wrapper see H2T-6 below |

Neither build has certificate mode (SEQ_CERT 0), so CERT workloads such as B9 are not board workloads on either.
The two differ when CERT firmware is loaded anyway: fw2 writes the certificate table ports +0x408/+0x40C at boot;
H2 (K4_75) accepts those stores on any build, H2T halts with a store access fault (cause 7) on a non-CERT build, the
listed h2t_arch §2 exception approved 2026-12-17. Seen in H2T-6 (B9 on K4: halt before any output). B9 cycle
identity (668,298) holds in SIM builds with SEQ_CERT 1.

Wall-clock time per hop is about 23 % longer (76.92 / 62.5) for the same cycle count. Firmware fw2 built for
`rv32i_zmmul` runs unchanged in halt mode (rv32im_zicsr is a superset, same memory map).

On the board, the G8 wrapper ties `gpio_in` to 0 and brings out no UART RX pin, so the external PLIC sources from those
pins never fire; timer, software and sequencer interrupts work.

## Evidence that exists (SIM / SYNTH / ROUTED-FPGA, no BOARD_MEASURED)

- RTL: H2T-1..H2T-5 merged on main (H2T-5 = c0acddd, 3a8c424, 754cee8), full regression and H2T-3/H2T-4 formal PASS.
- Bitstream `H2T5_K4_62` built by Codex from branch commit 3127b7f (RTL content identical to main), sha256
  `0a11ddc056c1b40bbd59f38f25c40ea780c4b18522799673ab23b3b1b49c6485`; its sources.list points into a removed worktree,
  so it is **not** used for a manifest.
- Rebuild from main with per-file source hashes: `H2T5_K4_62_main` (see "Rebuild" below).
- H2T-6 (562588e + 4dc8a8d, `v2/verify/h2t/RESULTS_H2T6.md`), SIM through the unchanged PL wrapper and bench with
  the exact build file list and generics: G8 speech and fault9 replays equal the archived G8 board-SIM CRCs; C08 on
  K4 PASS, H2 and H2T agree on every (timestamp, word), CRC 380d3327, 261,089 cycles at the final counter read;
  interrupt self-test (CLINT timer, CLINT software, sequencer-done through the PLIC) PASS, negative control fails as
  designed. This is the program for the board run in item 3 below.

## Before a manifest (owner's call for the board items)

1. Owner approves the target as a second, opt-in target (K4_75 stays the default and stays pinned).
2. Rebuild from a clean main commit with `sources.sha256` (done: H2T5_K4_62_main at 2dd5595), and a generator script for this target
   (a new script next to `make_target_manifest.py`, not an edit to it).
3. Board run on PYNQ-Z2 (needs the owner and the board): C08 and B9 receipts with `board_run.ps1`, cycle counts equal
   to SIM, plus one interrupt test (timer + sequencer IRQ in trap mode). Without this the target is SIM/SYNTH only.
4. Owner relays the manifest to fault-v-ecosystem; nothing here edits that repo.

## Rebuild

`bash v2/fpga/h2t_board/run_build.sh H2T5_K4_62_main 62.5 v1_zmmul_p CAND_ID:4 CPU_REQ_REG:1 CPU_REQ_DEC:1` on a clean
working tree at **2dd55951b6ec82a119544f67fe872b2350d4f955** (2026-12-19): pass, WNS +0.182 / WHS +0.025 ns, TNS 0,
DRC 0 errors, LUT 15,610 (29.34 %), FF 8,658, BRAM 14, DSP 25: identical to the Codex build.

- `out/H2T5_K4_62_main/sources.sha256`: all 41 inputs (RTL, `g8_board/pynq_z2_g8.xdc`, `g8_board/ps_preset.tcl`,
  `h2t_board/build_h2t.tcl`) hashed, each equal to its Git content at 2dd5595 (line endings normalised; both hashes listed).
- Bitstream `H2T5_K4_62_main.bit` sha256 `b261e2cc345f433e21514bdecbb09d6afe2451cbb36be7d43ab2135004cfeb2a`
  (4,045,673 B); HWH sha256 `8a826300e548ebe7374900283d20d867e82ae47601a665a8779ac60a02e49b5c` (143,304 B). Not in Git.
  It differs from the Codex build's bitstream hash although timing and utilisation are identical. Checked 2026-12-19
  with `cmp -l`: the two files have the same size and differ in 6 bytes, all at offsets 96-103, which is the header's
  build-time string (`02:00:26` vs `14:13:08`); the configuration data is byte-identical. The sources lists are
  identical too. A manifest binds this rebuild's hash, not the earlier file.
