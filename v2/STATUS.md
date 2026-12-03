# Fault-V 2.0 STATUS

- **Updated:** 2026-12-03
- **Current gate:** G0 (first batch done). **Verdict: INDETERMINATE — not GO.** Waiting for a human decision on direction.
- **Branch:** `research/fault-v2-diamond`, based on baseline `78ac5da`. Local tag `baseline/fault-v1-diamond-20261203`. Nothing is pushed.
- **Working copy:** `E:/Codex/Fault_V2_Diamond/fault-v`. The data (`../data/cwru`) and venv (`../venv`) are outside the repo.

## Acceptance matrix (`docs/acceptance/ACCEPTANCE.csv`, 64 rows)

| | PASS | PARTIAL | FAIL | BLOCKED | NOT_RUN |
|---|---|---|---|---|---|
| E (56) | 0 | 5 (E01–E05) | 0 | 0 | 51 |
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

## Needs a human decision

1. Direction (G00_REPORT §9). I recommend (a): run a pilot on harder data together with a GAP-head threat test, then make the GO/NO_GO call.
2. Written confirmation from the organizer on competition rules (AI use, same-work rule, public GitHub and anonymity).
3. Permission to push or tag on GitHub. The default is no.

## Next tasks (not tied to the direction decision)

- Read the closest papers in full and search IEEE Xplore for the two missing leads.
- Run a second-domain data pilot.
- Install the missing toolchain.
- Serial certifier (ADR-0005).

**Critical path:** the human decision on direction, then the harder-data pilot, then G0 GO/NO_GO. The internal plan has core prior-art review and the prototype done by 12/20.
