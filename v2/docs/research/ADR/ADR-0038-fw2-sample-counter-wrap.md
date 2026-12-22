# ADR-0038: The firmware's sample counter wraps after 2^32 samples

- **Date:** 2026-12-23
- **Status:** OPEN. The fix is verified in simulation and not applied; the owner decides.
- **Severity:** HIGH. Wrong classes without an error, in the default build of the fault model, in its intended use.

**Finding.** Reported by the ecosystem session on 2026-12-22 and reproduced here on the RTL of the whole SoC (SIM, `verify/soc/wrap32.py`,
`evidence/runs/fw2_wrap32_20261222T173754Z_a7ebe2/`). `runtime/fw2/fv2_main.c` counts samples in 32 bits. In a `-DFAST_GAP` build the hop in which the counter returns
to 0 has `n0 > n1`, so the rolling frame sum is not updated. That hop and all later ones are wrong until the core restarts: 17 of 17 hops in the run.

**When.** 2^32 samples since the last start: 99.4 h at 12 kHz (bearing model), 74.6 h at 16 kHz.

**Not affected.** Builds without `-DFAST_GAP` and the flat speech build (both run across the wrap, every hop right). Every board and benchmark run so far is far shorter.

**Also possible, by reading the code, not run.** (a) With a total stride that is not a power of two the count given to the sequencer jumps at the wrap and it stops with
BADCMD. (b) With a window whose number of frames T is not a power of two, the GAP head computes ring slots as `index % T`, and that jumps too: wrong classes, in builds
with and without `-DFAST_GAP`. The compiler allows both; every model in this repository has strides of 32, 128 or 256 and T of 32 or 64. The one-line fix below does
not cover (a) and (b).

**Workaround.** Restart the core before 2^32 samples (this firmware sends EPOCH only at start; firmware that can send one mid-stream needs only that). The stream then starts
again, so the first `window / hop` results are those of a stream start.

**Proposed fix.** `n0 = n1 - FV2_ADV` instead of `n0 = (t - FV2_HOP) / FV2_S` (`fix.patch` in the run). The hop is a whole number of frames, which the compiler checks.
Every hop is right across the wrap and from 0. Only `-DFAST_GAP` binaries change.

**Why it is not applied.** `runtime/fw2/` is pinned by the software ecosystem, and both target manifests (`contracts/fv2-pynq-k4_75`, `contracts/fv2-pynq-h2t-k4_62`)
contain the hash of this file. Applying it means new manifests, a rerun of the G7 and G8 firmware regressions and a new pin on the software side.

**Consequence.** E54 ("no Critical/High unresolved correctness bug") stays BLOCKED until the owner decides.
