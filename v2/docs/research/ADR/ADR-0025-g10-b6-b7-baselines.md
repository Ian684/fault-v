# ADR-0025: G10 baselines B6 and B7 on the 2.0 SoC (design, before stage 2)

- **Date:** 2026-12-09
- **Status:** ACCEPTED (design). Exactness evidence on tune streams is collected before the stage-2 freeze (ADR-0024 §4). Decided under the standing instruction to follow my recommendations.
- **Reviewer:** pending.

## 1. Problem

ADR-0024 defines B6 (full-window dense exact) and B7 (software-managed exact reuse on the same engine). Neither existed as firmware. Both must use the B10 hardware, model image and SRAM budget; only the state management may differ.

## 2. B6: full-window dense recompute (`runtime/fw2/fv2_main.c -DB6_DENSE -DB6_NCH=n`)

- Every hop: EPOCH (zero-fills the rings), then `n` chunks of S samples are read from the sensor FIFO and pushed through the same rings, conv entries and head as B10. `n = T + m`, where m is the smallest number of extra head frames that puts the first head frame's receptive field inside the fed samples (`run_g10.b6_chunks`; speech: R = 312 samples, S = 256, m = 1, n = 33). At the stream start `n = min(T + m, N)` and the feed starts at sample 0, so the zero history after EPOCH equals the contract's zero padding.
- Why the window is resent: one window is 8,192 samples and the SRAM budget is 18 KiB with 15 KiB of weights, so the history cannot be kept on chip. The host resends each window (the sensor stream of B6 has `n·S` samples per hop). This I/O is part of B6's L3 and is reported. L2 starts before the hop's first sequencer command (EPOCH), so it includes reading the chunks from the FIFO after the first one; this is part of what dense recompute costs on this SoC and is stated with every B6 number.
- Exactness argument: after EPOCH the rings hold the frames of a stream that starts at the first fed sample with zero history; every head frame used has its whole receptive field inside the fed samples, so it equals the frame of the true stream (numeric contract §1). The head ring is released during the chunk loop so it never overflows (`RELEASE(head, n1 + 1 − T)`).
- With `-DB6_DENSE` the GAP head uses the plain (re-summing) path: the rolling sum of FAST_GAP has no meaning after EPOCH.

## 3. B7: firmware-managed reuse (`tools/fv2c_b7.py`, `runtime/fw2/fv2_b7.c`, `-DB7_SWSTATE`)

- **Layout.** Same weights, biases, packing and budget as `fv2c.py`. Conv layer l reads a linear buffer of `keep_l + new_l` frames, `keep_l = k_l − s_l`, which is exactly the hardware ring capacity `C_l`. The head input is a linear buffer of `T + E` frames; E is the largest slack that fits the budget (speech flat hop 256: E = 90). Mirrored (double-written) rings were considered and rejected: they need 2× the state memory and the primary model then exceeds the budget by 104 B.
- **Per hop.** (1) Move the newest `keep_l` frames of each conv-input buffer to its front (speech: 6 + 16 + 0 words). (2) Copy the hop's samples from the FIFO after the keep region. (3) For every output frame of every conv layer, write the entry's buffer word (f7: input start, output frame) and RUN a DENSE_BUF job; the addresses of all but the last layer are a constant table from the compiler. (4) Last conv layer writes frame `p + j` of the head buffer; when the buffer is full, the newest `T − adv` frames are moved to the front first. (5) Head: flat = FC1 as a DENSE_BUF job over head frames `[p − T, p)`, then FC2; GAP = rolling frame sum (frames leaving the window subtracted before they can be overwritten) and FC1 on the CPU with the 1.0 RQNT8 instruction, exactly as B10's FAST_GAP.
- **Optimizations (equal effort with B10).** Constant job table, no per-job address arithmetic for layers 0..L−2, busy-poll without per-job error read (the error bit is sticky; it is checked once per hop before the outputs are written, so an error can never produce an unchecked output), word copies, amortized head compaction, FAST_GAP head. The engine work (jobs, MACs) per hop is the same as B10 (speech flat hop 256: 41 conv jobs + FC1 + FC2 = 43, as B10's 43).
- **What cannot be optimized away.** The sequencer accepts config writes only while idle, so the CPU cannot prepare the next job while the engine runs. This serialization is the cost that hardware state management removes; it is the quantity R03 measures.
- **Stamp placement.** L2 starts after the FIFO copy in both B7 and B10. B7's buffer-0 keep move (6 words at hop 256) happens before the copy and is therefore outside L2. This favours B7 by about 30 cycles (≈ 0.2%), i.e. it is conservative for the R03 claim. The other keep moves are inside L3.

## 4. Infrastructure changes

- `runtime/fw2/fv2_main.c`: `-DSTAMP` and `-DB6_DENSE` blocks; the default and `-DFAST_GAP` binaries of both test headers (speech flat, fault9 GAP) are byte-identical to before the change (checked, text and data sections).
- `runtime/fw2/build.sh`: `-DB7_SWSTATE` selects `fv2_b7.c`; every other build is unchanged.
- `verify/soc/run_soc.py`: options are split at the first `=` only (a flag like `-DB6_NCH=33` was truncated to `-DB6_NCH`, which defines 1; the first B6 run used 1 chunk and mismatched on 39/40 hops: kept as a failed dev run). No earlier invocation had a second `=`, so earlier results are unaffected.
- `benchmarks/g10/run_g10.py`: G10 runner (stamps, per-hop L0/L2/L3/jobs, oracle check). The testbench counts a hop every `kk + 2` output words; the runner passes `K + 4` because a stamped hop has `K + 6` words. A first version overwrote the `kk` field with max-cycles and timed out (dev run, kept).

## 5. Cells rejected by the compiler (both B7 and B10)

The primary flat model does not fit the budget at hop 1024 or 2048 under either B10 (`fv2c`) or B7 (`fv2c_b7`): the input ring alone grows with the hop. These cells are reported as `REJECTED_CAPACITY` for every 2.0 configuration; nothing is enlarged (ADR-0024 §2).

## 6. Amendment (2026-12-10): exactness-gate findings

- **B6 after a stream restart.** In the first full gate (`evidence/runs/g10_gate_20261209T191109Z_effd57c`), 14 of 14 B6 cells failed (B8 failed for the same reason). The hops that failed were the first ones after the restart at hop 100. Across both models, the number of failed hops times the hop size is about constant (speech 32×256, 16×512, 8×1024 and 3×2048; Paderborn 32×32 through 4×256). Each hop, B6 issues an EPOCH and refeeds the last `B6_NCH·S` samples, so until a full window had passed it still fed samples from before the restart. The oracle restarts with zero history. Fix (22f5dde): with `-DEPOCH_AT`, the firmware counts samples from the restart, and the runner's B6 sensor stream likewise sends only samples since the restart. A smoke test (Paderborn flat hop 32, 40 hops, restart at 20) passed 40/40 for both B6 and B8. The failed run is kept.
- **B7 kws10 GAP hop 2048.** The compiler accepted the cell, but the firmware link fails ("firmware region overflow: need >= 768 B of stack"): the buffers leave too little FWRAM for the stack. This is a capacity limit, so the cell is `REJECTED_CAPACITY` (the gate now treats a FWRAM link overflow this way), not a correctness failure. B10 runs this cell (200/200).
- The default and `-DFAST_GAP` firmware binaries are still byte-identical to the G7/G8 builds (speech and fault9 models).
- **Rerun (2026-12-10, `evidence/runs/g10_gate_20261210T002936Z_22f5dde`).** 48 cells: 33 OK, 7 REJECTED_CAPACITY, 8 NOT_APPLICABLE, 0 failures. Every OK cell matched the oracle on 200 of 200 hops with the restart at hop 100. B6 has 14 OK cells; its 2 rejected cells (speech flat 1024/2048) are over the 18,432 B capacity. B7 has 13 OK cells and 3 rejected (flat 1024/2048, GAP 2048). B8 has 6 OK cells and 2 rejected (flat 1024/2048). Its 8 GAP cells are not applicable because the certificate is defined on flat heads only. Together with the first run's B9 and B10 results, the exactness gate passes for B6 through B10.
