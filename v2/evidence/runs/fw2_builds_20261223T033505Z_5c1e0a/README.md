# Which firmware builds the second change of ADR-0038 affects

**Build comparison** (`builds.tsv`). `runtime/fw2` of 161d78a (before; taken from 5d0c8d7, which has the same firmware files) and adf656b (after), compiled for the same 28 pairs
of model and hop length with every set of flags in use, 222 builds:

| Result | Builds |
|---|---:|
| byte-identical | 221 |
| changed | 0 |
| does not link before or after the change: `kws10_gap_2048` as B7, firmware region overflow, known since ADR-0025 | 1 |

So no firmware image of a trained model changes. The scripts are `fwcmp.py` and `fwcmp.sh` in `../fw2_builds_20261222T234808Z_ddccf1/`. For the first change they found 42 changed builds, so they
do see a difference. The images here are the same as those of 161d78a in that table.
