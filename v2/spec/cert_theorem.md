# Certified head: theorem, finite widths, output contract (G6, E27 / E29)

Status: G6, 2026-12-04. This document completes `numeric_contract.md` §5 (Theorem C) and corrects one claim made there (§6 below).

It covers the RTL `rtl/bounds/fv2_cert_unit.sv` and the CERT entry of `rtl/state/fv2_seq.sv`. Scope is flat heads: FC1 over the frame-major features of the last T frames, then FC2. GAP heads run FC1 on the CPU, and the RTL unit does not support them.

## 1. Setting

| Symbol | Meaning |
|---|---|
| frames | x_{f,c} ∈ [0, 127] (ReLU outputs), f = 0..T−1, c = 0..C−1; features feat[f·C + c] |
| FC1 | a_j = B1_j + Σ_i W1_{j,i}·feat_i; h_j = relu(rqnt8(a_j, M1, sh1)) ∈ [0, 127] (contract §2) |
| FC2 | z_k = B2_k + Σ_j W2_{k,j}·h_j (exact int32); class = lowest k with z_k = max z |
| order | the hidden units are consumed in index order. Any weights-only order is realized offline by permuting FC1 rows, B1 and FC2 columns; this does not change z. |

## 2. Upper bounds U (Lemma 1, with trusted metadata)

- xmax_f = max_c x_{f,c}. The sequencer records it in hardware while the engine writes frame f into the head's input ring, and resets it to 0 at EPOCH. The software cannot write it.
- Pos_{j,f} = Σ_c max(0, W1_{j, f·C+c}) is a model constant.
- U_j = relu(rqnt8(B1_j + Σ_f xmax_f·Pos_{j,f})), computed by the unit itself in UCOMP: an exact 32-bit MAC, then the contract's rounding.

**Lemma 1.** 0 ≤ h_j ≤ U_j.

*Proof.*
- Each feat_i ∈ [0, xmax_f], where f is the frame of i. A negative weight contributes ≤ 0; a positive weight contributes ≤ W·xmax_f. Hence a_j ≤ B1_j + Σ_f xmax_f·Pos_{j,f}.
- rqnt8 is monotone non-decreasing for M1 > 0 (contract §2), and so is relu. That gives h_j ≤ U_j. ReLU gives h_j ≥ 0.

All frozen models have M1 > 0. Every real window checked in G6 satisfies the lemma; the generator asserts it.

## 3. Box test (Lemma 2) and soundness

After s units are consumed, the box is B_s = Π_{j<s} {h_j} × Π_{j≥s} [0, U_j]. By Lemma 1, the true h lies in B_s.

- **Pair scheme.** For every ordered pair (k, m), k ≠ m, with D = W2_k − W2_m:
  L_km(s) = (B2_k − B2_m) + Σ_{j<s} D_j·h_j + Σ_{j≥s} min(0, D_j·U_j).
- **Class scheme.**
  - lo_k(s) = B2_k + Σ_{j<s} W2_{k,j}·h_j + Σ_{j≥s} min(0, W2_{k,j}·U_j)
  - hi_k(s) = B2_k + Σ_{j<s} W2_{k,j}·h_j + Σ_{j≥s} max(0, W2_{k,j}·U_j)

**Lemma 2.** L_km(s) = min over B_s of (z_k − z_m). Likewise lo_k(s) = min z_k and hi_k(s) = max z_k over B_s.

*Proof.* Each objective is linear and separable in the coordinates. Its extremum over a product of intervals is attained coordinate-wise at an interval end; for an interval [0, U] that end gives min(0, c·U) or max(0, c·U).

**Theorem (soundness).**
- *Pair:* if L_km(s) > 0 for all m ≠ k, then z_k > z_m for every m ≠ k.
- *Class:* if lo_k(s) > hi_m(s) for all m ≠ k, the same conclusion holds.

In either case argmax z = k, and because the inequalities are **strict**, the lowest-index tie rule cannot select another class. Only one k can satisfy the test.

*Incremental form used by the RTL.*
- INIT starts every accumulator at its base and adds the box term of each unit: min/max(0, c·U_j).
- A step for unit j replaces that term by c·h_j: acc += c·h_j − min/max(0, c·U_j).
- After s steps this equals the definition. It is proven on a reduced instance by `verify/formal/cert` (E31) and checked against the definition in every RTL run, through the certificates (E28).

**Monotonicity.** B_{s+1} ⊆ B_s, so a certificate at step s stays valid for every later s. A shorter valid prefix is a weaker but true certificate; the checker accepts it.

## 4. Finite widths (proof obligations, checked for every frozen model)

`scripts/g6_widths.py` → `evidence/g6/widths.json`. Worst case over all inputs allowed by the contract:

| Quantity | Bound | Speech flat (primary) | All 4 frozen models |
|---|---|---|---|
| Pos_{j,f} | < 2^16 (table) | 234 | ≤ 536 |
| U accumulator | \|B1\| + 127·Σ Pos < 2^31 | 459,552 | ≤ 1,710,186 |
| U requant product | < 2^47 | holds | holds |
| per-step term | \|c\|·127 < 2^17 (18-bit signed) | 23,622 | ≤ 25,781 |
| pair accumulator | max\|ΔB2\| + 127·Σ\|D\| < 2^23 (WL = 24) | 146,793 | ≤ 156,558 |
| class accumulator | max\|B2\| + 127·Σ\|W2\| < 2^23 | 85,210 | ≤ 89,495 |
| logits | < 2^31 | 85,210 | ≤ 89,495 |

Every reachable accumulator value is a partial sum of the terms in the bound, so it lies within ± the bound. No intermediate value can wrap.

The two GAP models' bounds are listed for a software certificate only. The RTL unit does not run GAP heads.

## 5. Output contract (status 0x03 of `fv2_seq`) — E29

| Mode | Outcome | Status | Data |
|---|---|---|---|
| class-only (1) | certified while FC1 runs | valid, certified, **early**, class, steps | FC1 aborted and drained; FC2 skipped; logits **unavailable** (never zero-filled) |
| class-only (1) | certified after the last unit | valid, certified, class, steps = H | FC2 skipped; logits unavailable |
| class-only (1) | not certified | valid, logits_valid | **fallback:** FC2 runs; class = argmax(logits) |
| full (0) | any | valid, logits_valid; certified = test with all units exact | FC1 and FC2 complete |
| any | `cancel` | valid, cancelled | engine job aborted and drained; window released; ring state intact |

Notes:
- **Granularity.** The unit consumes hidden units as the engine writes them, 4 per packed word. A certificate that needs more than H − 4 consumed units (s ≥ 13 for H = 16) can only become true after the last word is written, so it is reported without an abort. The directed runs show this: certificates first possible at s = 13 are reported with steps = 16.
- **Contract error.** `contract_err` (h > U, a step before ready or beyond H) makes the result uncertified, so it falls back to logits. With trusted U it cannot occur in correct operation, and the formal check asserts that it never does.

## 6. Correction of the C2 statement (numeric_contract.md §5)

The C2 text said that corrupted metadata "therefore leads to the full computation, never to a wrong certificate". **That is too strong.**

- The per-step check h_j ≤ U_j only covers units that are actually consumed.
- With early exit, the certificate can be issued before an under-estimated U_j is ever compared with its h_j.
- Such a certificate rests on a box that does not contain the true h, so it can be wrong.

**Fix in G6:** U is computed by the unit from per-frame maxima that the sequencer itself recorded. No software-writable path into U or xmax exists (the RTL table port has no U entry). Certificates also carry U and xmax as evidence, and the independent checker recomputes both from the frames (E28). A U-1 tamper and an xmax-1 tamper are rejected in 100% of trials.

## 7. Evidence map

| Claim | Evidence |
|---|---|
| Lemma 1 on real windows | `verify/state/gen_cert.py`, which asserts h ≤ U on every window: random, real tune speech, directed |
| Theorem on real windows | every certified class equals the full-oracle class: 0 unsound certificates in all generator runs; every RTL status checked |
| Reduced exhaustive | `verify/formal/cert`: K = 3, H = 2, all weights / biases / U / h in range, both schemes; non-strict and no-release mutants fail; non-vacuity job fails as required. `verify/bounds/exhaustive_reduced.py` (G0): 5.9 M states. |
| Independent checker | `reference/cert_checker.py` and `verify/cert/cert_campaign.py` → `evidence/g6_cert_campaign.json` |
| Widths | `evidence/g6/widths.json` |
| Contract and output modes | `verify/state` cert sets: class-only, full, fallback (tie model), early exits (directed models), cancel at 5 phases |
