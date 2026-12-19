# DRAFT: H2T board target on PYNQ-Z2 at 62.5 MHz (not a manifest, not approved)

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
| Cycle counts | C08 258,532, B9 668,298 (SIM) | identical in halt mode (SIM, `regress_h2t5`) |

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

## Before a manifest (owner's call for the board items)

1. Owner approves the target as a second, opt-in target (K4_75 stays the default and stays pinned).
2. Rebuild from a clean main commit with `sources.sha256` (done: H2T5_K4_62_main), and a generator script for this target
   (a new script next to `make_target_manifest.py`, not an edit to it).
3. Board run on PYNQ-Z2 (needs the owner and the board): C08 and B9 receipts with `board_run.ps1`, cycle counts equal
   to SIM, plus one interrupt test (timer + sequencer IRQ in trap mode). Without this the target is SIM/SYNTH only.
4. Owner relays the manifest to fault-v-ecosystem; nothing here edits that repo.

## Rebuild

Filled in after the build finishes.
