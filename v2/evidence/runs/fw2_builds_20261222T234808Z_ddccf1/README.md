# Which firmware builds the fix changes

**Build comparison** (`builds.tsv`, `fwcmp.py`, `fwcmp.sh`). `runtime/fw2` from commit 387f477 (before the fix) and 161d78a (after), compiled for 28 pairs of model and
hop length with every set of flags in use, 222 builds:

| Result | Builds |
|---|---:|
| byte-identical | 179 |
| changed; every one has `-DFAST_GAP`, and every build with `-DFAST_GAP` is here | 42 |
| does not link before or after the fix: `kws10_gap_2048` as B7, firmware region overflow, known since ADR-0025 | 1 |

**Trial of a more general fix** (`general_fix_trial/`, SIM, four runs). It is NOT in the firmware and not approved. Three more lines keep the counter below 2^32 when the total stride or
the number of frames is not a power of two. They compile to nothing for every other model, and as written they need a window below 32,768 samples. The two shapes that are a known limit in `fw2_regress_20261222T234222Z_d64ca6` are then right, 40 of 40 hops each,
with and without `-DFAST_GAP`, across the point where the counter goes back.
