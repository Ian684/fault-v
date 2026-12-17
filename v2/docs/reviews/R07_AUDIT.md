# R07 audit | G6 optional H-P

2026-12-17 · Reviewed at `5bafc07e9e1a767a4fccbb9f9fc763bc56e0aec8`. Paths below are relative to `v2/`. Hashes are SHA-256 of file bytes in the Windows checkout or the original run.

**Recommend NOT_SUPPORTED. Record REJECTED_OPTIONAL as the disposition.** The pilot tested H-P. Its strict decision rule survived replay, but the modeled head already costs 42.0% more than full INT8 before paying for certification. This resolves the row through its explicit rejection alternative. PASS would imply demonstrated benefit. NOT_RUN describes the later B11 benchmark only. No waiver, missing prerequisite or mandatory gate failure is involved.

## Decision record

- `G00_REPORT.md` §5 proposed optional rejection (57%, 0.92× or 1.42×). `docs/baseline/BOTTLENECKS.md` line 27 explains the applicable case. DOT8 executes eight INT4 products in two beats, the same four products per beat as DOT4 INT8.
- `docs/research/ADR/ADR-0007-g0-verdict.md` line 29 and `STATUS.md` line 123 record the 1.42× negative result. The harder tasks and corrected exports in ADR-0007 concern C2/H-J. They supply no second H-P population. The R03 threshold does not apply here.
- `docs/research/ADR/ADR-0024-g10-registration.md` line 35 explicitly assigns R07 to B11, rejected at G0 and excluded from execution. This resolves the provisional wording in G00. R02 likewise uses NOT_SUPPORTED for a negative benefit finding.

## G0 evidence and replay

`evidence/INDEX.md` lines 11–15 matched all five hashes. EV-G0-PILOT resides under ignored `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/` in the read-only full checkout. A Git checkout alone omits those files.

| File | SHA-256 | Check |
|---|---|---|
| meta.json | `31ddbf5ff9f31f4fb5a3624773abb502b2c4f03ffaae0541ae2772e880fa627a` | seed 20261203, four tune file hashes verified |
| result.json | `54ccefca3be56e5dcb5a08e327d97a58da3d6572324c42c2f6d836235105ebe9` | mismatch_count 0, per_hop.128.int4_pilot |
| windows.csv | `7bc3086fdec32c540bb29b90fddb409f6c4b6de3f4006eedb08b75d6f62df3dd` | 6,612 at hop 128 |
| edge_windows.csv | `4f98157b7c3dee908a0d31d9fc6f7a4364620c5a257ff60b00a8f42782c05eb8` | 153 directed windows |
| EV-G0-MODEL `models/cwru_pilot/model_int8.json` | `c52125d100a066091bed44d0b126e9e281ec3b8214beea509260db036c2b649c` | FC1 8,192 weights, FC2 64 |

**SIM.** The original run reports dirty `?? v2/` at `78ac5daf`. I recovered the four sources from `c83330d93fcc24dd0e19d00ad3d6b3963d9e94a2`, matching each to meta.json including line endings. Current helper files differ. The pilot script itself matches SHA-256 `5cbf85d87b34dba88c6b2c5ec430ae3ac0a787ce1312e7e243980aee44d6856f`.

`scripts/g0_pilot.py` lines 105–131 approximate FC1 weights by 16 times a signed four-bit code. For each hidden unit, sum over frames the largest absolute weight error across channels times that frame's activation sum. Nonnegative activations make this an upper bound on absolute accumulator error by the triangle inequality. Monotone requantization and ReLU map the endpoints to a hidden box. In `runtime/stream_sim.py`, `_certify` tests the midpoint candidate against every rival using the bias difference plus the sum of the smaller endpoint products for each weight difference. Every lower margin must exceed zero. A tie or uncertain comparison reruns the full INT8 head. This establishes the pilot logic for class selection only.

Original command from `scripts/` was `python g0_pilot.py --model ../models/cwru_pilot/model_int8.json --hops 128,64,256,512 --oracle-every 1`. Only the first hop exercises H-P. I used the project Python 3.12.10 with `-B` in memory, calling `run_stream` with hop 128, rf 68, empty competing heads and `Int4Head` (meta, pair) on load 2 files 99/107/120/132 and `edge_case_streams`. I checked keys, cold flags, full classes, certificates and MACs against the CSVs. All recorded oracle_exact flags were 1. I reused those oracle checks and skipped the unrelated sweep. No sealed inputs were read.

```text
set                  windows  certified  fallback  vs full mismatches
tune                    6612       3782      2830                   0
  warm subset           6608       3781      2827                   0
edge                     153         85        68                   0
```

**THEORETICAL.** Rerunning `summarize` on the typed CSV rows reproduced both INT4 entries exactly. Exclude four cold starts and all edge cases. Each warm row pays 8,192 INT4 MACs. Each fallback adds 8,256 INT8 MACs. Thus the mean cost relative to full INT8 is `w4 × 8192 / 8256 + 2827 / 6608`. Certification rate is 0.5721852300242131.

| INT4 weight | Mean head work | Cost / full INT8 |
|---|---:|---:|
| 1.0, Fault-V equal product throughput | 11724.038740920098 | 1.420062831991291 |
| 0.5, hypothetical double throughput | 7628.038740920097 | 0.9239388009835389 |

The script discards the checker cost and omits frame sums, error propagation, endpoint requantization and control. Nonnegative overhead can only increase this MAC budget. Even the hypothetical saving has no demonstrated all-in benefit. These ratios describe head work only. They establish neither elapsed cycles nor energy, and leave memory traffic effects unmeasured.

## G6 cross-check and scope

`G06_REPORT.md` §§3–5 and ADR-0021 cover exact hidden-unit certificates (H-C). Their E27–E31 results do not validate INT4 weight approximation or measure B11. The following files matched `evidence/g6/SHA256SUMS` and the paths in `evidence/INDEX.md` lines 116–119.

| File under evidence/g6 | SHA-256 | Class and result |
|---|---|---|
| widths.json | `b56f9dcedfd33a761e9edf77cc624524ae50230e12b17180928d49d7385eae58` | THEORETICAL · reran `scripts/g6_widths.py <out>` in memory, all four models OK, JSON matched. GAP software only |
| cert_campaign.json | `26b9be970a2c04be0956c8493298c58d37a96a559d2f04d049192387e94805f1` | SIM · recorded 430/430 genuine accepted and 5,043/5,043 attacks rejected |
| policy.json | `1370fb9356d359fac9dabe8449284149585ca5d5ff2aeeff9efbe0f5eb93302b` | SIM · median plain 2,147 cycles, CERT_FULL 5,601/3,010 and FIXED_CLASS 5,539/2,948 (pair/class) |

I reran `scripts/g6_policy.py <out> seq_cr_p1.log seq_cr_p1_c1.log models/speech_pilot/kws10_c/model_flat_s1.json speech_tune_stream.npy 120` with output in memory. Inputs were the full checkout's read-only `verify/state/` logs and the sibling data directory's `derived/` tune stream. The resulting JSON matched policy.json. At P=1, hop 256, both schemes recorded zero early exits in 68 class windows. Modeled hop speedups from the SIM medians were 0.8114× and 0.9480×. No SYNTH, ROUTED, BOARD_MEASURED or ASIC_ESTIMATED result enters the H-P decision.

**Open documentation issue.** G06 §4 says every speech window needed all 16 units. The ideal first-certifiable histogram in policy.json gives pairwise counts 1/3/116 at units 14/15/16 and class count 120 at 16. ADR-0021 mentions 2 of 82. The ideal unit counts differ from observed exits with four-unit granularity. The origin of the 82-window denominator remains unclear and does not affect R07.

## Proposed ACCEPTANCE.csv row

```csv
R07,O,G6,H-P: strict INT4->INT8 bound/fallback with net benefit incl. cost; else REJECTED_OPTIONAL,H-P: strict INT4->INT8 bound/fallback with net benefit incl. cost; else REJECTED_OPTIONAL,NOT_SUPPORTED,EV-G0-PILOT;EV-G0-MODEL,"python v2/scripts/g0_pilot.py --model v2/models/cwru_pilot/model_int8.json --hops 128,64,256,512 --oracle-every 1",result.json SHA256 54ccefca3be56e5dcb5a08e327d97a58da3d6572324c42c2f6d836235105ebe9,"REJECTED_OPTIONAL (ADR-0007 and ADR-0024 B11). SIM CWRU4 tune hop 128 verified 3781/6608 warm certificates and 2827 fallbacks. THEORETICAL head cost 1.42006x full INT8 before bound overhead at equal product throughput. B11 not run. See docs/reviews/R07_AUDIT.md.",Codex
```
