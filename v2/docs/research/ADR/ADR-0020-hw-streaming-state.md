# ADR-0020: Hardware streaming-state sequencer (G5: E24, E25, E26; closes E15 tag wrap)

- **Date:** 2026-12-04
- **Status:** ACCEPTED (G5 gate: see §6)

## 1. Decision

`rtl/state/fv2_seq.sv` holds the streaming state in hardware:
- a ring table (base, capacity, frame bytes, hi, slot_hi, rd_lo per ring);
- a layer table (CONV / DENSE_RING / DENSE_BUF entries);
- the index checks (`rtl/state/fv2_ring_chk.sv`);
- an embedded `fv2_dot_engine2`.

The CPU issues four kinds of commands: EPOCH, INPUT (r, count), RUN (e, n_end) and RELEASE (r, idx). On the primary model that is **6 commands per hop instead of 43 engine descriptors**.

Ring state is **not** a per-slot tag RAM. Three mechanisms replace it:
- **Invariant I:** sequential writes mean a ring of C slots holds exactly frames [hi − C + 1, hi].
- **EPOCH zero-fill:** the slots then hold frames −C … −1, which are 0. This is exactly the contract's padding rule.
- **Read check** (STALE) and **write check** (OVERWRITE).

The full argument is `spec/theorem_R.md`, which also covers the supported-graph contract, Theorem R, Lemma W and the capacity rule.

The engine's B port gained an optional ring mode (`b_lim`, `b_wrap`) so that windows that straddle the ring end are read in index order.

## 2. Alternatives considered

| Option | Verdict |
|---|---|
| Per-slot (index, epoch) tags, as in the software engine | Rejected for hardware. It costs a tag RAM of C entries per ring and an epoch counter that can wrap. It checks the same property (b) that Invariant I and the range check give for free, because writes are sequential. |
| CPU keeps ring state and issues per-position descriptors (G4 D1) | Kept as the fallback. It costs about 43 descriptors per hop and puts correctness in firmware. |
| Mirrored (double-written) rings so windows never wrap | Rejected: it doubles ring writes and memory. The engine's ring-mode B port costs one compare-subtract. |

## 3. Verification (all SIM unless marked)

**Full-stream runs** (`verify/state`, generator `gen_stream.py`, tb `tb_seq.sv`).
- Every hop's T last-layer frames, and for the flat model also the hidden layer and logits, are compared bit-exactly with a **full-recompute `Oracle.window`**. There is no reuse in the reference.
- Six sets, all PASS: 35,988 checks over 270 checked hops.

| Set | Model, hop | P | W | Scenario | Checks |
|---|---|---|---|---|---|
| sp_p1 / sp_p4 | speech flat s1, 256 | 1 / 4 | 10 | 36 hops + EPOCH + 8 hops; reset + reconfigure + 4 hops; errors; undersized ring; recovery | 7,242 each |
| f9_p1 / f9_p4 | fault9 GAP s2, 128 | 1 / 4 | 10 | same structure (GAP head: CPU reads frames + RELEASE) | 6,272 each |
| f9_p1_w9 | fault9, 128 | 1 | 9 | index wrap every 512 samples | 5,504 |
| f9_p1_w16 | fault9, 128 | 1 | 16 | default width | 3,456 |

**Error behaviour.** Every command's error cause is compared with `Mirror`, an unbounded-integer reference of the ring rules. These match exactly:
- STALE: window not produced yet; also the undersized ring for fault9.
- OVERWRITE: input twice without consuming; count > C; producer into an undersized ring for speech.
- ALIGN, ENGINE (engine OVERLAP), BADCMD (before the first EPOCH; negative position count).
- Sticky error, and recovery by EPOCH.

**Formal.**
- `verify/formal/ring_chk`: **Lemma W proven exhaustively** for W = 6 and W = 8 (FORMAL, combinational, all inputs within the bounds). Two mutants fail: no slot wrap correction, and unsigned overwrite compare.
- `verify/formal/engine2`: P1–P9 bounded at depth 36 for P = 1 and P = 4. Every descriptor field, start, abort, data and backpressure are free every cycle. P9 is "ring-mode B reads stay inside the ring". Mutants `mut_noring` and `mut_errissue` fail. The replays show the failing assertions are P9 (line 69) and P6 (line 65), as intended (`result_mut.txt`). Run times: P=1 196 s, P=4 438 s.

**Negative controls (simulation).** All mutants are cut from the final RTL by `scripts/mkmut.py`.
- 8 sequencer mutants: no STALE, no OVERWRITE, no input OVERWRITE, 32-bit end compare, no EPOCH fill, release without +s, no ALIGN, no slot commit. See `verify/state/mutants_seq_result.txt`.
- 7 engine mutants. See `verify/feed2/mutants_result.txt`.

## 4. Bugs found in G5 (all fixed, all recorded)

1. **Configuration decode (sequencer).** The layer index came from `cfg_addr[6:3]` instead of `[5:3]`, so layer writes were dropped. Found by the first stream run.
2. **W-bit wrap compare (sequencer).** `n + 1 == n_end` was evaluated at 32 bits and never matched after a wrap, so a RUN overran its end. It only showed with W = 9 (layer-1 positions wrap). The failing log is kept (`seq_f9_p1_w9_before_wrapfix.log`), and mutant s4 reintroduces the bug.
3. **Compare mis-evaluated in simulation.** An overwrite compare written as `!(sd(x) < $signed(W'(cap)))` evaluated as passing for x = cap in xsim. Trace: n = 7, dov = 7, cap = 7, yet no error. The same construct worked in another place.
   - I did **not** establish whether this is a simulator defect or my misreading of SystemVerilog sizing rules.
   - All ring arithmetic was therefore moved into `fv2_ring_chk` with explicit (W+1)-bit operands, and that module is proven formally (Lemma W).
4. **Timing (sequencer and engine).**
   - The first OOC build of the sequencer had WNS −8.4 ns.
   - Root cause in the engine: G4's standalone OOC builds timed the descriptor validation only from unconstrained input ports.
   - Inside the sequencer, the path from the descriptor registers through validation to `accept` became visible: −3.0 / −3.7 ns for D1 / D2 standalone once registered.
   - Fixes:
     - Engine: the descriptor is sampled, the spans are registered, and the check is registered. `accept` now needs `start` held for 4 cycles, and the job always runs the validated copy.
     - Sequencer: ring operands are registered in POS1, checks in S_CHK, and offsets and ALIGN are done in POS2.
   - Final OOC results (xc7z020, 10 ns): D1 +1.028 ns, D2 +0.570 ns, sequencer P=1 +0.041 ns, P=4 +0.101 ns.
   - ADR-0019's G4 table is corrected accordingly.

## 5. Cost

**Area** (OOC, xc7z020, AW = 14, W = 16, NR = 5, NL = 8):

| | LUT | FF | DSP | WNS @10 ns |
|---|---|---|---|---|
| fv2_seq P=1 (incl. engine 1,404 LUT, ring checks ~510 LUT) | 2,820 | 1,854 | 12 | +0.041 |
| fv2_seq P=4 | 5,860 | 3,070 | 18 | +0.101 |

**Cycles per hop**, steady state (SIM; INPUT + all RUNs + head):

| | P = 1 | P = 4 |
|---|---|---|
| speech, hop 256 | 14,590 (engine jobs alone 14,287: +2.1%) | 4,216 (engine jobs alone 3,923: +7.5%) |
| fault9, hop 128 | 3,775 (3,510: +7.5%) | 1,520 (1,247: +21.9%) |

At 100 MHz a speech hop is 146 µs of a 32 ms budget, a duty cycle of 0.46% (P=1).

Since the descriptor-staging change, each engine job costs about 3 more cycles than in G4. The engine utilization tables of ADR-0019 were re-measured with the final engine (`evidence/g4/engine2_utilization.json`); the differences are within 1% (speech P=1 14,287 vs 14,282, P=4 3,923 vs 3,904; fault9 P=1 3,510 vs 3,521, P=4 1,247 vs 1,236).

## 6. Gate

| Row | Status | Basis |
|---|---|---|
| E24 | PASS | `spec/theorem_R.md`: contract, Theorem R (base, induction, boundary), Invariant I, Lemma W (mechanized for W = 6 and 8), capacity rule |
| E25 | PASS | ring / epoch / invalidation; gap (EPOCH), wrap (W = 9 / 10 / 16), reset, stride (8/4/8 and 4/4/2), padding (cold windows) |
| E26 | PASS | all reused nodes (last-layer frames, hidden, logits) bit-exact against full recomputation over whole epochs; 0 mismatches |
| E15 | PASS | tag wrap (Lemma W proof plus W-sweep runs); ready/valid, abort and reset formal for engine2 (P1–P9, depth 36); M1/M2 engine formal (ADR-0017). The unbounded proof remains future work and is stated as such. |

**Limits:**
- Everything is SIM / FORMAL_BOUNDED / ROUTED-OOC. Nothing is integrated in the SoC yet (G7).
- The CPU-side cost per hop is still modelled.
- The speech stream is seeded random int8, while CWRU uses real data.
- The GAP head's frame reads by the CPU are outside the hardware checks; the CPU uses `hi` / `slot_hi` from the status registers.
- The sequencer's timing margin is thin (+0.04 ns).
