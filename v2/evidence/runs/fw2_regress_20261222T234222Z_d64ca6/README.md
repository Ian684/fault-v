# Firmware regression after the fix of the sample counter (ADR-0038)

SIM: RTL of the whole SoC with behavioural SRAM models, xsim 2022.2, clean commit 161d78a. Every hop is compared with the oracle.
Command: `cd v2/verify/soc; python fw2_regress.py`. 42 tests, all ended as they must. `meta.json` has every result and the input hashes.

| Group | Tests | Result |
|---|---:|---|
| `wrap`: the counter across 2^32 samples, five trained models with `-DFAST_GAP` | 8 | every hop right |
| `wrap`: old line put back (`fast_old`, negative control) | 1 | wrong from the hop of the wrap on, 7 of 24 right, as before the fix |
| `wrap`: builds without `-DFAST_GAP` (GAP and flat head) | 2 | every hop right |
| `wrap`: two model shapes that no trained model has (below) | 6 | from 0 right; two known limits at the wrap |
| `soc`: the FAST_GAP runs of G7 and G8 | 12 | every hop right, 102 cycles per hop more than before the fix (0.3 %) |
| `h2t`: the same build on the H2T core | 1 | every hop right |
| `mut`: ten mutants of G7 and their control run | 11 | control passes, 10 of 10 detected |
| `fv2c`: compiler tests | 1 | all pass |

**Known limits at 2^32 samples, not changed by the fix.** Both need a restart of the core before that point.

- `t24_fast`: `-DFAST_GAP` and a number of frames in the window that is not a power of two (here 24). Classes are wrong from the wrap on, without an error.
  The build without `-DFAST_GAP` is right (`t24_plain`).
- `s48_fast`, `s48_plain`: a total stride that is not a power of two (here 48). The sequencer stops with an error (`SEQERR ee010055`), no wrong class comes out.

Every trained model of this project has a total stride of 32, 128 or 256 and 32 or 64 frames, so neither limit applies to them. The two shapes were made for this test, with random weights.
