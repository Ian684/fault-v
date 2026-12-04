# Theorem R: exact streaming reuse, and its hardware realization (G5, E24)

Status: G5, 2026-12-04. This document completes the sketch in `numeric_contract.md` §4 and states what the hardware (`rtl/state/fv2_seq.sv`, `fv2_ring_chk.sv`) guarantees and why. Evidence pointers are in §7.

## 1. Supported graph contract

A model is supported iff it satisfies all of the following:

- **G1. Conv chain.** A chain of L causal Conv1D layers. Layer l has k_l taps, stride s_l with 1 ≤ s_l ≤ k_l, C_{l−1} input channels and C_l output channels. The output is relu(rqnt8(acc, M_l, sh_l)) as in contract §2.
- **G2. Indexing.** Global-time indexing: output (l, n) reads inputs (l−1, n·s_l + s_l − k_l … n·s_l + s_l − 1). Any value at a negative index, of any layer, is 0. Layer 0 is the int8 input stream x[g], g ≥ 0.
- **G3. Head.** Either a flat head (FC1 over the last T frames of layer L, frame-major, then FC2), or a GAP head (frame sum of the last T frames, then FC1 and FC2; FC1 runs on the CPU, because the sum is not int8).
- **G4. Window and hop.** S = Π s_l and T = W/S. A window ends at t with (t+1) mod S = 0. The hop h is a positive multiple of S, and h ≤ W.
- **G5. Layout.** For the hardware path, every frame is C_l bytes. (C_l · cap_l) mod 4 = 0, and the first input index of every window is word-aligned in its ring. The hardware checks the alignment (ALIGN error) and does not assume it.

The frozen models satisfy G1–G5:
- speech kws10_c flat s1: strides 8, 4, 8; S = 256; T = 32; h = 256.
- fault9_v1 GAP s2: strides 4, 4, 2; S = 32; T = 32; h = 128.
- Paderborn pu3: strides 4, 4, 2; S = 32; h ∈ {32, 64, 128, 256}.

Not supported:
- Non-causal padding, dilation, pooling inside the chain, skip connections, and a hop that is not a multiple of S. Each of these is rejected; none is approximated.
- `runtime/stream_sim.Plan` already raises on a hop that is not a multiple of S. The G1 freeze therefore moved speech from hop 128 to hop 256 (ADR-0011).

## 2. Theorem R (exactness of reuse)

**Claim.** Let E be any engine that, within one epoch, satisfies three conditions:
- (a) it computes each (l, n) at most once, from inputs it reads from storage;
- (b) every storage read of (l−1, j) returns the value E itself last wrote for (l−1, j) in this epoch, or 0 if j < 0;
- (c) it computes (l, n) by the layer function with the same weights.

Then every value E holds for (l, n) equals the oracle's full recomputation O(l, n). Consequently every window's frames, hidden layer, logits and class equal the oracle's.

**Proof.** Strong induction on (l, n), ordered by layer and then by index.

- **Base, l = 0.** E's layer-0 values are the input samples written into the input ring. O reads the same samples, and both use 0 for negative indices.
- **Boundary, negative indices.** For any l, j < 0 gives 0 in O by contract G2. In E it gives 0 by (b).
- **Step, (l, n) with n ≥ 0.** E computed (l, n) once, from the k_l inputs (l−1, j), j ∈ [n·s + s − k, n·s + s − 1].
  - By (b), each input read is E's own value for (l−1, j), or 0 if j < 0.
  - By the induction hypothesis, each of those values equals O(l−1, j).
  - The layer function is deterministic: exact integer dot product, then rqnt8 and ReLU.
  - So E(l, n) = O(l, n).
- **Head.** It reads the T last-layer frames through (b), which by the step equal O's, and applies the same deterministic head.

∎

So Theorem R reduces exactness to one storage property, (b). The software engine (`stream_sim.Ring`) enforces (b) with per-slot (index, epoch) tags and raises `StaleRead` otherwise. The hardware enforces (b) by Invariant I and the read check below.

## 3. Hardware realization: Invariant I

Each ring r has three pieces of state:
- cap_r slots;
- hi_r, the last written index;
- slot_hi_r, the slot of hi_r.

Writes go to the slot after slot_hi_r and set hi_r := hi_r + 1. This holds for INPUT, which writes `count` frames in order, and for RUN CONV, which writes positions in order and nothing else.

**Invariant I.** At every point of an epoch, slot q of ring r holds the value of the unique index j ∈ [hi_r − cap_r + 1, hi_r] with j ≡ q (mod cap_r). Indices j < 0 in that range hold 0.

- **Base (EPOCH).** EPOCH writes 0 into every slot and sets hi = −1 and slot_hi = cap − 1. The range is then [−cap, −1], all negative, all 0. This matches the contract's padding exactly, so cold windows need no special case.
- **Step (write of hi + 1).** The write goes to slot (slot_hi + 1) mod cap ≡ hi + 1. It replaces index hi + 1 − cap, the only index that leaves the range. All other slots are unchanged.

**Read check.** A window [a, a + k − 1] is read only if hi − (a + k − 1) ≥ 0 and hi − a < cap. Otherwise the sequencer raises STALE and performs no access. Under this check every read index lies in the resident range. By Invariant I the read returns E's own value for that index, so (b) holds.

The window's word address is base + slot(a) · fb / 4, and the engine's B port wraps at the ring end (`b_lim`, `b_wrap`). The k frames are therefore read in index order even when they straddle the ring end. The real-model runs test this.

**Write check (OVERWRITE).** A consumer releases the frames it will never read again: rd_lo := a + s after window a, because the next window starts at a + s. A write of frame n requires n − rd_lo < cap.
- This check is not needed for (b): a premature overwrite would be caught later by the read check.
- It turns a too-small ring into an immediate, attributable error at the producer instead of a STALE at the consumer.

## 4. Lemma W (finite index width; "tag wrap")

The hardware keeps hi, rd_lo, n and a modulo 2^W. W = 16 is the default, so layer-0 indices wrap every 65,536 samples, about 8 s at 8 kHz. Wrap is therefore a normal, frequent event, not a corner case.

**Lemma W.** Suppose 1 ≤ cap, k < 2^(W−2), |hi − a| < 2^(W−2) and |n − rd_lo| < 2^(W−2), all in true integers. Then STALE, OVERWRITE, slot(a), slot(n) and ALIGN computed on W-bit residues equal the same definitions on true integers.

**Proof.**
- Every quantity compared is a difference d of two true indices with |d| < 2^(W−1).
- The W-bit residue of d, read as a two's-complement number, equals d exactly.
- The comparisons are of d against 0 or against cap < 2^(W−1), so they agree.
- The slot of a is computed as slot_hi − (hi − a), corrected once by + cap. This is valid because 0 ≤ hi − a < cap whenever the read check passes.

∎

- **Mechanized.** `verify/formal/ring_chk/` proves the lemma for the RTL module `fv2_ring_chk` exhaustively for W = 6 and W = 8. Every input combination within the bounds is checked against wide-integer definitions. Two mutants (no slot wrap correction; unsigned overwrite compare) fail.
- **Why the bounds hold in operation.**
  - Positions are processed in order. The first position whose window is not yet produced is reached with hi − (a + k − 1) ≥ −s, so a STALE is reported while the distance is still small.
  - The OVERWRITE check keeps n − rd_lo < cap.
  - The planner keeps cap below 2^(W−2).
- **Simulation.** The full-stream runs use W = 9, 10 and 16, so the input index wraps many times per run.
- **Bug this caught.** One RTL bug was found exactly here: a 32-bit-wide end-of-run compare that never matched after a wrap. It was caught only at W = 9 (see ADR-0020).

## 5. Capacity

With hop h a multiple of S, ring l (the output of conv l, read by conv l+1) needs cap_l ≥ new_l + k_{l+1} − s_{l+1}, where new_l = h / Π_{i ≤ l} s_i. The input ring is ring 0, with new_0 = h. The last ring needs cap ≥ T.

**Proof.** Consider the state just after the consumer has run. The oldest frame it still needs is its next window start, rd_lo = (hi + 1) − (k − s). The producer then writes new_l frames before the consumer runs again. They fit iff hi + new_l − rd_lo < cap, i.e. new_l + k − s − 1 < cap.

- The planner in `verify/state/gen_stream.py` uses exactly this value, rounded up so that C · fb is a multiple of 4.
- Undersized rings (one slot short) are detected by the hardware, as STALE or OVERWRITE, in the stream runs.

## 6. Epochs, invalidation, reset

| Event | Action | Why it is correct |
|---|---|---|
| Stream gap, out-of-order data, model update | CPU issues EPOCH | Contract §1 says each of these starts a new epoch. EPOCH re-establishes Invariant I from scratch. |
| Hardware reset | Clears all ring and config state and sets `inited = 0`. Every command except EPOCH then fails with BADCMD. | No read can see pre-reset data. |
| Any error | Sticky. Only EPOCH is accepted afterwards. | A stream never continues past a broken invariant. |

There are no per-slot tags, so there is no epoch-counter wrap to handle. `epoch_id` is informational only.

## 7. Evidence map

| Claim | Evidence |
|---|---|
| Theorem R on real models, whole epochs | `verify/state` stream runs: every hop's T frames, and for the flat model also hidden and logits, are compared bit-exactly with a full-recompute `Oracle.window`. Models: speech flat at hop 256 (P = 1, 4) and fault9 GAP at hop 128 (P = 1, 4, W = 9, W = 16). Includes cold windows, a mid-stream EPOCH, a hardware reset and re-configuration, and error recovery. |
| Invariant I, read and write checks, error causes | Every command's error cause is compared with `Mirror`, an unbounded-integer reference model of §3. Tested errors: STALE, OVERWRITE (input and producer), ALIGN, ENGINE, BADCMD, sticky error, undersized ring. |
| Lemma W | `verify/formal/ring_chk` (proof, W = 6 and W = 8) and the W = 9 / 10 / 16 stream runs. |
| Negative controls | 8 sequencer mutants (`verify/state/mutants_seq_result.txt`) and 2 Lemma W mutants. |
