# Fault-V 2.0 STATUS

- **Updated:** 2026-12-03
- **Current gate:** G2 batch 1 done (G02_REPORT.md): counters PASS, 1.0 profile, M2 feed chosen, BMC found+fixed stale completion. Next: descriptor validation, reset/abort, SoC integration of engine + state rings.
- **Branch:** `research/fault-v2-diamond`, based on baseline `78ac5da`. Local tag `baseline/fault-v1-diamond-20261203`. Nothing is pushed.
- **Working copy:** `E:/Codex/Fault_V2_Diamond/fault-v`. The data (`../data/cwru`) and venv (`../venv`) are outside the repo.

## Acceptance matrix (`docs/acceptance/ACCEPTANCE.csv`, 64 rows)

| | PASS | PARTIAL | FAIL | BLOCKED | NOT_RUN |
|---|---|---|---|---|---|
| E (56) | 2 (E06, E12) | 12 | 0 | 0 | 42 |
| R (6) | 0 | 0 | 0 | 0 | 6 |
| O (2) | 0 | 0 | 0 | 0 | 2 |

## Latest data

All results are SIM / op-count estimates on the CWRU tune split. Evidence: g0_pilot_20261203T074141Z_33948b0c.

- **Exactness:** streaming engine vs oracle 6,612 / 6,612 windows at hop 128, plus 2,279 spot-checked at other hops and 153 edge cases. Certificate mismatches: 0. RTL certifier: 9,619 steps, 0 errors, 6/6 mutants caught. Reduced exhaustive check: 5.9 M states, 0 unsound.
- **Speedups at hop 128:**
  - B7/B6 (reuse): 4.96×.
  - B9/B7 (reuse + certified head):
    - 1.102 at op weight 1
    - 1.023 at op weight 2
    - about 1.13 if the bound updates overlap in hardware
  - B8/B6 (certified head alone): 1.02.
  - H-P: INT4 head cost 1.42× on the Fault-V datapath, so not supported.
- **Accuracy:** 100% on tune. The dataset is too easy and does not represent the target workload.

## Blocked / missing

- Toolchain: RISC-V GCC, Spike, Verilator and an SMT solver are missing. Formal verification is blocked, and G1/G3 need these tools.
- Literature: no full text has been read yet. Two leads named in the spec were not found.
- Competition: the AI-use rule is not on the public pages, and eligibility needs confirmation. Both need a human to contact the organizer.

## Second batch (direction (a), 2026-12-03)
- CWRU fault9 (cross-load) and Speech Commands kws10 (speaker split, 0 overlap): all oracle spot checks exact, 0 certificate mismatches.
- Deployable B9/B7 on non-trivial tasks: 0.68-1.04 (needs >= 1.20). GAP head on fault9: INT8 92.8% vs flat 90.0% and 1.73x cheaper than flat B7.
- Speech INT8 PTQ loses 14-18 pp (needs QAT in G1).
- Local only: nothing pushed (user rule 2026-12-03).

## Alt-1 G0 (human chose Alt-1, 2026-12-03) - ADR-0008
- Fault-V 1.0 feed measured: 7.01 cyc/group (0.57 MAC/cycle). New engine microprototype: 1.01-1.02 cyc/group (98-99%), 0 errors, 540 LUT vs 1,015 (no validation logic yet).
- HW-state vs SW-state (theoretical): >= 1.2x only for small hops with GAP heads (1.23-1.42 nominal); otherwise <= 1.13.
- Verdict: CONDITIONAL GO, pending human approval; R03 INDETERMINATE.

## G1 first batch (2026-12-03)
- Exporter tap-order bug found and fixed (ADR-0009). All 12 models re-exported. Export check 12/12 PASS; native C 12/12 bit-exact.
- 1.0 regressions reproduced cycle-identical (744 runs).
- B1 firmware measured on the 1.0 RTL (hop 128, cycles per window):
  - GAP: B7-SW 276,487; B6 1,946,377.
  - flat: B7-SW 358,877; B6 2,033,079.
  - The cost model underestimated the 1.0 control overhead by about 3.2x.

## Needs a human decision

1. G1 freeze proposal (G01_REPORT §6). Recommended: Speech kws10 as the primary domain, hop 128 = 16 ms; CWRU fault9 as the secondary domain; improve the speech model on tune before freezing.
2. Written confirmation from the organizer on competition rules (AI use, same-work rule, public GitHub and anonymity).
3. GitHub: user said do not push (2026-12-03); everything stays local.

## Next tasks (not tied to the direction decision)

- Install the missing toolchain (needed by any direction).
- Speech INT8: QAT / input scaling (G1 model work, needed by any direction).
- After the direction is chosen: a new novelty search for that direction (full text, IEEE Xplore hardware streaming accelerators), re-register the hypotheses, then G1.
- ADR-0005 (serial certifier) is moot under NO_GO and only kept for the record.

**Critical path:** the human decision on direction, then the harder-data pilot, then G0 GO/NO_GO. The internal plan has core prior-art review and the prototype done by 12/20.
