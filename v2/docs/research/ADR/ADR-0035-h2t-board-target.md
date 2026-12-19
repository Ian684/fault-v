# ADR-0035: H2T board target on PYNQ-Z2 at 62.5 MHz (fv2-pynq-h2t-k4_62)

Date: 2026-12-19. Status: **APPROVED** (board run passed, manifest version 2). Approved pre-board by the project
owner on 2026-12-19 (reply: 核准).

## Context

H2T (`v2/rtl/h2t/`, `v2/spec/h2t_arch.md` v0.5.0) adds CSRs, M/U modes, precise traps, CLINT, PLIC, PMP and divide
to the H2 SoC. PRESILICON_PLAN P4b calls for one new board target for it (ecosystem step H5: FaultSDK, FaultCC,
FaultSim, FaultOS, FaultDebug and FaultStudio wait for it). After H2T-5, the K4 configuration closes timing on the
PYNQ-Z2 at 62.5 MHz and fails at 66.7, 71.4 and 76.9 MHz. The draft
(`v2/docs/proposals/H2T_TARGET_62_DRAFT.md`) compared it with fv2-pynq-k4_75 and listed what a manifest needs.

## Decision

- **Target:** `v2/contracts/fv2-pynq-h2t-k4_62.target.json`, generated and checked by the new
  `v2/scripts/make_target_manifest_h2t.py`. That script imports helpers from `make_target_manifest.py`, which is not
  changed.
- **Second, opt-in target.** fv2-pynq-k4_75 stays the default target and stays pinned at f7272017. Nothing here
  edits the ecosystem repo; the owner relays the manifest.
- **Build:** H2T5_K4_62_main, built from the clean tree at 2dd5595, with generics CAND_ID 4, CPU_REQ_REG 1,
  CPU_REQ_DEC 1 and SEQ_CERT 0 (the same generics as K4_75).
  - Timing: FCLK0 62.5 MHz, WNS +0.182 ns, WHS +0.025 ns, DRC 0 errors.
  - All 41 build inputs are bound by their working-tree hash and their Git hash.
- **Status APPROVED_PRE_BOARD.** The evidence is SIM and Vivado timing only, with no BOARD_MEASURED result:
  - SoC regression and formal: H2T-5.
  - Board-level SIM through the unchanged PL wrapper: H2T-6. C08 CRC 380d3327 at 261,089 cycles, with H2 and H2T
    equal word for word, and the interrupt self-test passes.
  - The board run is listed in the manifest as pending. It needs the owner, the board and a new board key, plus an
    H2T bundle wrapper, because `make_bundle.py` reads `g8_board/out` only.
- **Software-visible differences from K4_75:**
  - ISA rv32im_zicsr: CSRs, M/U modes, PMP and divide.
  - CLINT/PLIC interrupts, with MEIP one cycle after the PLIC state. A claim may return 0.
  - Halt-on-trap at reset, with the K4_75 halt causes.
  - Halt mode is identical to K4_75 except for the seven h2t_arch §2 cases. On this build that includes CERT
    firmware: K4_75 acknowledges stores to +0x408/+0x40C, while H2T halts on them with store_access (7).
  - On the board, the gpio_in and UART RX interrupt sources never fire, because the wrapper ties gpio_in to 0 and has
    no RX pin.
  - Wall-clock time per hop is about 23 % longer, because 62.5 MHz is slower than K4_75's 76.92 MHz.

## Consequences

- When the board run passes, a new manifest version adds the receipts and sets the status to APPROVED, in a new
  commit with this ADR updated. If it fails, the run is kept and the status stays pre-board.
- Any change to a bound file needs a new manifest at a new commit; `verify` fails otherwise.

## Board run (2026-12-19): PASS, status APPROVED

The owner made the board available and logged in to its Jupyter; Claude ran runs 2-4 there. All at FCLK0 62.5 MHz,
PL ID 0xF2B00100, PARAMS 0x90083128, BOARD_MEASURED. Evidence: `v2/evidence/h2t_board/board/`.

- Run 1 (owner, `board_run_h2t.ps1`): H2T62_speech_test, 12,000 windows, PC oracle verify PASS, 0 mismatches.
- Run 2: C08 hw_crc 380d3327, equal to the H2T-6 SIM; verify PASS.
- Run 3: IRQ self-test 0x600D0007, halt cause 9, CRC 448ff8b0, equal to the SIM.
- Run 4: 30-minute stress, 1,398,000 windows, 699/699 segments, 0 mismatches (PC verify PASS). The receipts are kept
  outside Git and bound by sha256 (`receipts_stress_20260930T104617Z.EXTERNAL.txt`).
- Board cycle counts are larger than SIM because the Python host paces the input; they are not SoC cycles.
- Not done: restoring the 1.0 demo overlay after the runs (the board was left on H2T).

Manifest version 2 binds these receipts and summaries (`bound_files.board_evidence`) and the H2T board scripts, and
sets the status to APPROVED. fv2-pynq-k4_75 is unchanged and stays the default.
