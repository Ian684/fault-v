# ADR-0021: Certified head (G6: E27–E31) — built, verified, measured, and switched off by default

- **Date:** 2026-12-05
- **Status:** ACCEPTED

## 1. Why G6 is engineering work after the C2 NO_GO

C2 (ADR-0007) found no worthwhile speedup from early certification, and the human chose Alt-1. The spec still lists E27–E31 as Essential rows. It forbids removing or weakening rows, and ENGINEERING_COMPLETE requires every E row to PASS even when the research result is negative (spec §11).

So G6 implements and verifies the certified head as a correct, optional feature, and measures its cost honestly. The research hypothesis it served stays NOT_SUPPORTED.

## 2. What was built

- **`rtl/bounds/fv2_cert_unit.sv`** (row-serial), two bound schemes:
  - **pairwise margins:** K(K−1) rows, the C2 scheme;
  - **per-class logit intervals:** K rows with lo/hi.
- **Trusted bound (bound engine).** U_j = relu(rqnt8(B1_j + Σ_f xmax_f·Pos_jf)) is computed in the unit. The xmax values are per-frame maxima that the sequencer records while the engine writes the frames, and they are cleared at EPOCH. Neither U nor xmax has a software write path.
- **`fv2_seq` CERT entry.**
  - FC1 runs as one engine job, and the unit snoops each packed h word.
  - Class-only mode: when certified while FC1 runs, the engine job is aborted (drained) and only (class, certified, steps) is reported.
  - Otherwise, and always in full mode, the FC2 entry runs and the logits are valid.
  - A `cancel` input aborts and drains a CERT/DENSE job and releases the window. It never touches CONV jobs, which would break Invariant I.
  - The output contract is status register 0x03 (`spec/cert_theorem.md` §5).
- **`CERT_EN` parameter.** 0 removes all certificate hardware and rejects CERT entries with BADCMD.
- **Certificate format `fv2-cert-v1`** and an independent checker, `reference/cert_checker.py`. The checker shares no code with the oracle, runtime, generators or RTL.

## 3. Correction of the C2 claim (soundness gap found while designing the tests)

The C2 text in `numeric_contract.md` §5 claimed that corrupted metadata only ever leads to the full computation. **That is false with early exit:** a unit whose U_j is under-estimated may never be consumed before the certificate is issued.

G6 closes the gap by computing U in hardware from hardware-recorded maxima. The checker also re-derives U and xmax, and the U-1 and xmax-1 tampers are rejected in 100% of trials. The full statement is in `spec/cert_theorem.md` §6.

## 4. Evidence

| Row | What | Result |
|---|---|---|
| E27 | `spec/cert_theorem.md` (Lemma 1 with trusted U, Lemma 2, soundness, strict ties, monotonicity) and `scripts/g6_widths.py` | all width obligations hold for all 4 frozen models (`evidence/g6/widths.json`); 0 unsound certificates and Lemma 1 holds on every generated window |
| E28 | `verify/cert/cert_campaign.py` on 11 RTL runs | **430/430 genuine certificates accepted; 5,043/5,043 attacks rejected** (3,775 TAMPERED, 408 INVALID, 860 UNKNOWN). Truthful weakenings are reported separately (`evidence/g6/cert_campaign.json`). |
| E29 | `verify/state` CERT sets: random, real speech (tune), directed early-exit models, tie model, P=1/4, both schemes, cancel at 5 phases | all PASS; class-only, early exit (directed: abort at 0–11 units), fallback to logits (tie model: 13/13, class 0 by the tie rule), full mode, cancel/drain; ring frames stay bit-exact after every head |
| E30 | `scripts/g6_policy.py` (measured head cycles, real speech, hop 256, P=1) + OOC synth | see §5 |
| E31 | `verify/formal/cert` (bounded formal, SMALL reduced instance) + `verify/cert_exh` (exhaustive RTL oracle, reduced domain) | see §4.1 |

**E31 harness bug (fixed, recorded).** The first PDR run returned a counterexample. Its trace had U equal to b1, which is correct. The failing assertion was the harness's own U sanity check, written as a hierarchical reference to the unit's internal U memory, which mis-evaluated in yosys. The check now uses the unit's `u_dbg` port.

The bounded engine (`abc bmc3`) had stalled for over 25 minutes at the first frame where certification is reachable. This is why PDR is used.

### 4.1 E31 result

**Instance.** `fv2_cert_unit` RTL with K=3, H=2, T=1. The harness writes every table entry itself, computes U through the unit's own UCOMP path from free B1 values, and drives free h within [0, U].
- The ORIGINAL ranges (W2, B2 up to ±8) are inconclusive: PDR timed out on the sound designs at about 2,350 s.
- So a SMALL instance is used: W2 ∈ [−1, 1], B2 ∈ [−2, 2], B1 ≤ 3, WL = 8.

**Properties.**
- If certified, the certified class equals the true argmax (lowest-index tie rule).
- No contract error.
- steps ≤ H.
- U equals the expected value.

**1. Bounded formal (abc bmc3, SMALL; `cert_bsmall_result.txt`).**

| Job | Result |
|---|---|
| pair | no violation in frames 0–83 (cap 3,420 s) |
| class | no violation in frames 0–63 (cap 3,420 s) |
| depth coverage (assert "never all H steps done and idle"; must FAIL) | pair fails at frame **79**, class at frame **55** |
| `mut_nonstrict` (`> 0` → `>= 0`) | **FAIL** at frame 51: an unsound certificate on a tie |
| `mut_norelease` (box term not released after a step) | PASS to depth 90; see below |

The depth-coverage jobs show that a complete transaction finishes within the checked bound for both schemes:
- **pair:** finishes at frame 79, checked to 83;
- **class:** finishes at frame 55, checked to 63.

The transaction covers table writes, UCOMP, INIT, the initial scan, both steps and their scans. So every reachable state of one complete transaction from reset is checked. This is a bounded result.

**PDR on SMALL.** It refuted `mut_nonstrict` in 58 s. It was inconclusive on the sound designs (3,446 s cap). **No unbounded claim is made.**

**2. Exhaustive RTL oracle (xsim; `verify/cert_exh/exh_result.txt`).**

The domain covers every case below:
- W2 ∈ {−1, 0, 1}^6, B2 ∈ {−1, 0, 1}^3, U ∈ {0, 1, 2}^2 (computed by the unit from B1), and every h ≤ U.
- 708,588 cases per scheme.
- After the box and after each step (3 checks per case), the RTL (certified, class) must EQUAL an exact box test computed in the testbench. Any certificate must also equal the true argmax.

Results:

| Run | Result |
|---|---|
| pair | ALL PASS; 949,776 certified checks |
| class | ALL PASS; 812,592 certified checks |
| `mut_nonstrict` | FAILED, 821,022 errors |
| `mut_norelease` | FAILED, 174,171 errors |

**Independent cross-check.** A Python brute force that evaluates the box over its explicit corner points (`verify/cert_exh/brute_count.py`) gives the same certified counts. The testbench also checks that every domain value is hit equally (`DOMAIN w_sum = b_sum = 0`).

**Why `mut_norelease` passes formal but fails exhaustive.** Not releasing the box term keeps the bound pessimistic. The mutant never certifies wrongly; it misses certificates. The formal properties assert soundness only, while the exhaustive oracle asserts exact equality, so it also checks completeness. The two checks are complementary, and this result is the evidence that they are.

**Testbench bug found and fixed.** The first exhaustive run reported ALL PASS for both schemes with the same 1,000,755 certified count. That did not match the brute force, and pair and class cannot certify equally often.

The cause:
- The enumeration decoded its loop index with `automatic int wc = wcode, bc = bcode;` and in-place `wc /= 3`.
- xsim 2022.2 mis-decoded this: for `wcode=0` it produced W2 = −1 −1 0 0 0 0, not all −1.
- So the run did not cover the stated domain.

The fix:
- The decode is now non-mutating, `(wcode / 3^i) % 3 − 1`.
- A standalone counter run with the fixed decode reproduces the brute-force counts exactly.

The bad run is kept as `exh_result_bad_decode.txt`. No other testbench in the repo uses this pattern (grep).

**Verdict E31: PASS**, within these limits:
- formal is bounded (one complete transaction from reset) and covers a reduced instance;
- the exhaustive oracle covers a reduced domain under a fixed command schedule;
- real-width correctness rests on the width obligations (E27), simulation and the checker campaign (E28).

## 5. Cost (E30) and decision

**Head cycles per window**, real speech tune stream, frozen model, hop 256, P=1, SIM. Medians; ORACLE_HINDSIGHT is a mean and an ideal bound only.

| Policy | Pairwise | Class |
|---|---|---|
| ALWAYS_FULL (plain head, no bounds) | 2,147 | 2,147 |
| CERT_FULL (bounds + full output) | 5,601 | 3,010 |
| FIXED_CLASS (certify, early exit) | 5,539 | 2,948 |
| DYNAMIC (certify only after an early exit) | 2,147 (never triggers) | 2,147 |
| ORACLE_HINDSIGHT (ideal: known first certifiable unit, no bound cost) | 2,077 | 2,083 |
| **Hop speed vs ALWAYS_FULL** | FIXED 0.81, ideal 1.005 | FIXED 0.95, ideal 1.004 |

- On real speech, every window certifies only after all 16 hidden units (the pairwise scheme could certify 2 of 82 windows at unit 14 or 15). **Even perfect hindsight gains < 0.5% per hop.**
- The bound work (U: H·(T+3) cycles, box init R·H, scans) is pure overhead.
- **Area / timing (OOC, xc7z020, 10 ns, sequencer P=1):**

| Build | LUT | FF | DSP | WNS |
|---|---|---|---|---|
| no certificate (`CERT_EN=0`) | 2,854 | 1,876 | 12 | **+0.028 ns** |
| + pairwise unit (2,477 LUT) | 6,174 | 5,587 | 15 | −5.994 ns (~62 MHz) |
| + class unit (1,595 LUT) | 5,302 | 3,724 | 15 | −5.362 ns (~65 MHz) |

The first, fully parallel pairwise unit, `fv2_cert_unit_parallel.sv`, cost **28,229 LUT / 26,333 FF** on its own (whole sequencer 33,773 LUT, WNS −5.4 ns). It was replaced by the row-serial design.

**Decision.**
- The default policy is **ALWAYS_FULL**, and the SoC is built with `CERT_EN=0`.
- The certified head remains available (`CERT_EN=1`) as a verified option. The class-interval scheme is the cheaper of the two.
- H-C / the R-row certificate benefit is recorded as **NOT_SUPPORTED** with this evidence; no speedup is claimed.

## 6. Limits

- GAP heads are not supported by the unit: their FC1 runs on the CPU, with frame-sum features.
- Class-only early exit has a granularity of 4 hidden units (packed words). The pairwise unit is slower per unit (2R cycles) than FC1, so it lags the engine.
- The speech random sets use seeded random input; the real-speech set uses the tune split (the test split stays sealed).
- E31 formal is bounded (pair to frame 83, class to frame 63, each beyond one complete transaction) on a SMALL reduced instance; PDR is inconclusive, so there is no unbounded proof. The exhaustive oracle covers a reduced domain. Real-width correctness rests on the width obligations plus simulation and the checker campaign.
