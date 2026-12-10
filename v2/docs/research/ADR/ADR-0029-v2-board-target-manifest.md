# ADR-0029: 2.0 board target manifest (PYNQ-Z2 K4_75)

Date: 2026-12-10. Status: **APPROVED** by the project owner on 2026-12-10.

## Context

The ecosystem project (K7, INT01–INT08, OS03, SDK08) needs one authoritative 2.0 target before firmware it
generates can run on the board as 2.0-compatible. The ecosystem's BOARD_HANDOFF asks for the source commit,
ISA, ABI, boot, numeric rules, stream and counters, the PYNQ-Z2 bitstream and HWH digests, and the recovery method.

## Decision

- **Target:** `v2/contracts/fv2-pynq-k4_75.target.json`, generated and checked by `v2/scripts/make_target_manifest.py`.
- **Candidate:** the G8 board candidate K4_75 (76.923 MHz, CAND_ID 4, CPU_REQ_REG = CPU_REQ_DEC = 1). It is the only
  2.0 build with BOARD_MEASURED evidence: 12,000 windows with 0 mismatches, plus a 30-minute stress run.
- **Hardware commit:** f7272017. Every repo file is bound by the sha256 of its Git object at that commit.
- **Bitstream sources:** the 35 files the bitstream was built from are bound by two hashes each: the CRLF bytes
  Vivado read (they equal the build's own `sources.sha256`) and the LF Git blob.
- **What it covers:**
  - **ISA:** the 1.0 RV32I decoder plus Zmmul, and the twelve 1.0 custom instructions.
  - **ABI:** fv2-abi-v1 (`spec/abi_v1.md`) with ilp32 and the gcc 13.2.0 flags.
  - **Boot:** the AXI BOOT_ADDR/BOOT_DATA word loader, used while the SoC is held in reset.
  - **Numeric rules:** `faultv2-int8-causal-conv1d-v0`, with `reference/oracle.py` as the reference.
  - **Stream format:** `0xF2000000|hop`, K logits and the class.
  - **PL register map:** CRC-32, cycle and FIFO counters.
  - **Board identity:** ID `0xF2B00100`, PARAMS `0x90083128`, as read on the board in G8.
- **Recovery:**
  1. **In a session:** stop the job, keep the logs, and write CTRL=2.
  2. **Restore 1.0:** load the 1.0 demo overlay (commit 14f0b9d, bit `5de1d7a3…`, hwh `afc50202…`). It is the same
     image the ecosystem v1 lock pins, and it passed 20/20 on the same board right after K4_75.
  3. **Cold recovery:** power-cycle the board. The PL configuration is volatile and nothing is written to boot media.
  4. **Access cleanup:** the owner removes the temporary G8 access on the board.

## Limits

- The G9 ASIC and the G10 B0–B10 baselines are not part of this target; they are SIM, SYNTH or ROUTED only.
- No board throughput claim is made, because the Python host limits the board to about 1.2 ms per hop.
- The header of `numeric_contract.md` still reads "DRAFT for G0". The manifest records this as a known gap.
- What the PYNQ image loads at power-up was not checked.

## Approval

The project owner approved this target on 2026-12-10. The approval commit sets `status = APPROVED` and
`owner_approval`. It does not change the hardware commit f7272017 or any binding, and `verify` passes after it. Any later change to a bound file needs a new manifest version.
