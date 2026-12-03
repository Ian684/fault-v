# ADR-0016: Stale-completion bug in fv2_dot_engine found by BMC

- **Date:** 2026-12-03
- **Status:** FIXED
- **Severity:** HIGH. This is a protocol bug. The spec forbids stale completion.

**Finding.**
- Tool: yosys 0.33 + yosys-smtbmc + z3, depth 30.
- Harness: `verify/formal/fv2_dot_engine_formal.sv`, with arbitrary data, backpressure and start.
- Counterexample: if `start` is asserted in the cycle in which `busy` falls, the new job is accepted. The previous job's `done` is registered one cycle later, so it fires inside the new job.
- Why simulation missed it: the simulation testbench always waited for `done` plus 3 cycles before starting a new job, so it never hit this.

**Fix.**
- `accept = start && !busy && !busy_q`. A new job starts only after the previous job's `done` has fired.
- `accept` is exported, so the controller and the formal harness can bind each job's counters to the job that was actually accepted.
- Cost: one idle cycle between back-to-back jobs.

**Re-verification.**

| Check | Result |
|---|---|
| BMC P1–P5, M2 (dual-port) | PASSED, depth 30 |
| BMC P1–P5, M1 (single-port) | PASSED, depth 30 |
| BMC negative control: mutant e5 restores `start && !busy` | FAILS, as required |
| Simulation, M1 and M2 | 0 errors |
| Simulation mutants | 3 of 4 killed; e1 is equivalent |

**Properties checked.**
- P1: queue depth ≤ 4.
- P2: in-flight counter never wraps.
- P3: write payload stays stable while stalled.
- P4: writes == M and groups == G·M at `done`.
- P5: no read issued while idle.

The bound is 30 cycles, which covers complete jobs with G, M ≤ 3. Longer jobs are not covered.
