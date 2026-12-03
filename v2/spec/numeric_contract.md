# Numeric contract — `faultv2-int8-causal-conv1d-v0` (G0 pilot draft)

Status: **DRAFT for G0**. It defines the semantics the oracle (`v2/reference/oracle.py`) and the streaming engine (`v2/runtime/stream_sim.py`) both implement, in independent code. G1 freezes a version of this contract together with the primary model and data split. Changing it after G1 needs an ADR.

## 1. Stream and padding (global-time causal semantics)

- The input is one int8 stream `x[g]`, with sample index `g ≥ 0` counted from the start of the current **epoch**. A reset, a gap, a model update or out-of-order data starts a new epoch.
- Every layer `l` has its own global output index `n`. A value at a negative index, in any layer, is **0**. This is the only padding.
- Conv layer `l` (kernel `k`, stride `s`, `k ≥ s`): `acc[n,co] = b[co] + Σ_ci Σ_{i=0}^{k-1} w[co,ci,i] · in[ci, n·s + s − 1 − i]`. Output `n` reads only inputs with index `≤ n·s + s − 1`, so the layer is causal.
- A window ends at sample `t` with `(t+1) mod S = 0`, where `S = Π s_l` (32 in the pilot). It uses the last `T = W/S` last-layer frames `N−T … N−1`, where `N = (t+1)/S`. A hop that is not a multiple of `S` is **rejected**, because no stride-phase reuse is defined for it.
- A window is **cold** if its receptive field (68 samples in the pilot) reaches before index 0. Cold windows are still exact under this semantics, and they are reported separately.

This is not the per-window zero-padded CNN, so per §5.1 of the spec it can be reused without approximation. Theorem R (§4) is stated for this semantics only.

## 2. Requantization (identical to Fault-V 1.0 `RQNT8`)

`rqnt8(acc, M, sh, zp=0)`: `scaled = acc·M` computed exactly (48-bit in hardware, with `M` int16 and `0 < sh ≤ 31`). Round half away from zero by magnitude: `mag = (|scaled| + 2^(sh−1)) >> sh`. Restore the sign, add `zp`, then clamp to `[−128, 127]`. The activation is `relu(rqnt8(·)) ∈ [0,127]`.

This function is **monotone non-decreasing in `acc`** for `M > 0`, which §5 depends on. The proof: `|scaled|` rounding by magnitude is symmetric and monotone on each sign half, it is continuous at 0 (rounding 0 gives 0), and clamping and ReLU are monotone.

## 3. Head and decision

- FC1: `a_j = B1_j + Σ_i W1[j,i]·feat[i]`, where `feat[f·C + c]` is frame-major. Then `h_j = relu(rqnt8(a_j, M1, S1)) ∈ [0,127]`.
- FC2: `z_k = B2_k + Σ_j W2[k,j]·h_j`, exact int32, with no requantization.
- Class = argmax of `z`. Ties go to the **lowest index**.
- Full output contract: `(class, logits z, hidden h)`. Class-only contract: `(class, class_certified=1, logits=UNAVAILABLE)`. Logits that were not computed are never zero-filled.

## 4. Theorem R: exact reuse (proof sketch, to be completed formally in G5)

Claim: with the semantics in §1 and the same epoch, every last-layer frame the streaming engine reads equals the oracle's value.

Proof by induction on (layer, output index). The base case is layer 0: inputs are raw samples, or 0 at negative indices, for both implementations. For the inductive step, output `(l, n)` is a deterministic function of the inputs `(l−1, n·s+s−k … n·s+s−1)` and of the weights. The engine computes each `(l, n)` exactly once per epoch and stores it in a ring slot tagged with `(n, epoch)`. A read succeeds only if the tag matches, otherwise it raises `StaleRead`. So every value that is read was computed from inputs that, by induction, equal the oracle's.

The capacity condition is that the ring holds `n` until its last consumer `(l+1, n')` has run. Here `n' ≤ ⌊(n + k_{l+1} − 1)/s_{l+1}⌋`, and the engine advances one last-layer frame at a time, so the capacity `cap_l ≥ k_{l+1} + (new_{l+1} − 1)·s_{l+1}` is sufficient. The G0 planner checks this, and a shrunken ring is caught by the negative control.

## 5. Theorem C: hidden-major certificate

The state is a box `B = Π_j [lo_j, hi_j]`. A processed unit has `lo_j = hi_j = h_j` (exact). An unprocessed unit has `lo_j = 0` and `hi_j = U_j`, where `U_j = relu(rqnt8(B1_j + Σ_f xmax_f · Pos_{j,f}))`. Here `Pos_{j,f}` is the sum of the positive entries of `W1[j]` over frame `f`, and `xmax_f` is the maximum of frame `f`, stored with the frame.

**Lemma 1 (U is an upper bound).** Every `feat ≥ 0` and every `feat ≤ xmax_f` within its frame, so `a_j ≤ B1_j + Σ_f xmax_f·Pos_{j,f}`. By monotonicity (§2), `h_j ≤ U_j`. The lower bound `h_j ≥ 0` holds by ReLU.

**Lemma 2 (exact box minimum).** For a pair `(k,m)` let `D = W2[k] − W2[m]`. The minimum of `z_k − z_m` over `B` equals `(B2_k − B2_m) + Σ_j min(D_j·lo_j, D_j·hi_j) =: L_km`. The objective is separable and linear in each coordinate, so its minimum lies at a vertex of each interval.

**Theorem.** If `L_km > 0` for every `m ≠ k`, then for the true `h ∈ B`, `z_k > z_m` for all `m ≠ k`. So `argmax z = k`, and because the inequality is strict, no tie rule can change the result.

**Incremental update.** When unit `j` becomes exact, `L_km ← L_km − min(D_j·0, D_j·U_j) + D_j·h_j`. This is equivalent to recomputing Lemma 2 from scratch. RTL equality is checked by `v2/verify/bounds` (9,619 steps, 0 errors).

**Runtime contract.** Soundness needs `0 ≤ h_j ≤ U_j ≤ 127`. The hardware checks `h ≤ U` and `U ≤ 127` on every step. If either fails, a sticky `contract_err` is set and the unit never certifies for that window. Corrupted metadata therefore leads to the full computation, never to a wrong certificate.

**Widths.** `|D| ≤ 254`, `h, U ≤ 127`, and each per-step product fits in 17 bits (signed). The register `L` needs `|L| ≤ max|ΔB2| + H·254·127`, which is `105 + 516,128 = 516,233 < 2^20` for the pilot model. So `WL ≥ 21` is sufficient, and the model compiler must check this bound for each model. `a_j` fits int32 (`|a_j| ≤ |B1| + 512·127·127`).

**Evidence class.** Lemmas 1–2 and the theorem are a hand proof (THEORETICAL). They are backed by a reduced exhaustive check (`exhaustive_reduced.py`: 5.9 M states, 0 unsound certificates, and a non-strict negative control that fails) and by SIM checks on the real-data pilot. A machine-checked proof is G6 work (E27, E31).

## 6. Not covered

Confidence, top-k, anomaly scores, calibrated probabilities, per-window normalization, nonlinear pooling, hops that are not multiples of `S`, and INT4 as an exact path. INT4 is only an approximation that falls back to INT8; see H-P.
