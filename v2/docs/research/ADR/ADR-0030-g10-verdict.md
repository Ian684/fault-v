# ADR-0030: G10 verdict — frozen benchmark, pre-registered rows, documented shortfalls

- **Date:** 2026-12-12
- **Status:** ACCEPTED (agent verdict under the owner's delegation; the owner may overturn it).
- **Evidence:** EV-G10-FROZEN (`evidence/g10/`), `G10_REPORT.md`.

## 1. What was run

The frozen run of ADR-0024/ADR-0028 (`evidence/runs/g10_frozen_20261210T085408Z_e2cd0de`) is complete: 1,992 records,
OK 1,356 (every hop exact against the oracle), REJECTED_CAPACITY 330, NOT_APPLICABLE 306, ERROR 0, MISMATCH 0.
Eight infrastructure failures were rerun by name under ADR-0028 §8; their first attempts had no data, and all eight reruns are OK and exact.
The registered `analyze.py` (sha256 19b01477…) produced `summary.json` (sha256 3b9d85b7…).

## 2. Pre-registered rows (ADR-0024 §7, primary cell)

| Row | Result | Verdict |
|---|---|---|
| R01 | B6/B10 34.50× [34.40, 34.63] | SUPPORTED |
| R02 | B10/B9 0.980× | NOT_SUPPORTED |
| R03 | B7/B10 1.096× [1.093, 1.101], below 1.20 | NOT_SUPPORTED |
| R04 | utilization 89.9% (≥ 80%); no Pareto gain at equal resources: routed `u_eng` 1,766 LUT vs A0 `u_acc` 1,288 LUT, more FF and DSP | NOT_SUPPORTED |
| R05 | 34.50× and MAC −96.4% | SUPPORTED |

R04 needs both parts. The resource part was judged only after the run, from the G8 routed checkpoints read again at depth 12
(`fpga/g10_pareto/hier.tcl`). The rule was not reinterpreted. Per-LUT efficiency (about 4.6× A0) is reported as a description, not as a claim.

## 3. Supplementary measurements (not registered, outside the hash lock)

- `benchmarks/g10/time_tables.py`: time at a common 50 MHz and at each configuration's own clock. The source and evidence class of each clock are recorded; B3 is ASSUMED, B4/B5 are core-only OOC, and B8/B9 are NOT_RUN.
- `benchmarks/g10/l4_cold.py`: L4 from each run's own log, cross-checked against the record. 894/894 agree.

## 4. Verdict

**G10: PASS WITH DOCUMENTED SHORTFALLS.**

Rows: E46, E47, E48 and E11 PASS; E49 PARTIAL; R01 and R05 PASS; R02, R03 and R04 NOT_SUPPORTED.

Shortfalls:
1. Board measurement (ADR-0024 §8) is NOT_RUN. Agent board access was removed on 2026-12-11, and it needs the owner's board session.
   Per §8 the SIM result is the evidence, and the board row is NOT_RUN, not passed.
2. E49 has no equal-area comparison: no ASIC area yet, and B4/B5 have core-only OOC clocks.
3. The headline hardware/software co-design claim (R03) is not supported. Most of the gain is the exact-reuse algorithm (B6→B7 31.5×), and the hardware state engine adds 1.10×.

No threshold was lowered and no registered rule was changed.

## Addendum (2026-12-12, after the ecosystem's independent recomputation)

- The ecosystem recomputed every R01-R05 verdict from the committed raw run (3b8adbd) without analyze.py, and all of them match summary.json. Verdicts unchanged.
- Registered but not collected (ADR-0024 §5), documented shortfalls: L1 per-job cycles, bytes read/written per memory region, stack high-water by painting. Peak SRAM exists only as the compiler plan (`budget` in each record). G10_REPORT §7 items 3-4.
- Report wording fixed: all 330 REJECTED_CAPACITY records are 2.0 cells; the B0-B5 kws10 exclusions are registry metadata, not records.
- `evidence/g10/` is stored byte-exact (`-text`). SHA256SUMS hashes are the CRLF bytes written on Windows, and the earlier LF-normalized blobs did not match them.
- Implementation vs registration text (Codex review, `docs/reviews/CODEX_R1_TRIAGE.md` t3 #2-3): analyze.py `improved()` requires CI lower bound > threshold and median ≥ max(threshold, 1.05). ADR-0024 §7 states median ≥ threshold and CI excluding 1. The verdict also does not fold in failed pairs or the exactness blocker. On the frozen numbers both rules give the same R01-R05 verdicts (R01 CI [34.40, 34.63]; R02 and R03 fail under either rule; 0 exactness failures, 30/30 primary units). analyze.py stays hash-locked and unchanged.
- Hop budget corrected: the speech stream is 8 kHz, so hop 256 is 32 ms. B10 at 76.9 MHz uses 0.73 % of it, not 1.5 %.
