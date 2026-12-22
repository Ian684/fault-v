#!/usr/bin/env bash
# ocv_so.sh <so tag> <percent>: nine corners of a signed layout with an OCV derate (early 1-p, late 1+p, cells and wires, data and clock)
# on top of the reviewed SDC, from the sign-off SPEFs and ODB. Result: signoff/<tag>/pvt/ocv<percent>.txt. Stricter than the verdict.
set -euo pipefail
H=$(dirname "$(realpath "${BASH_SOURCE[0]}")"); . "$H/h2c_env.sh"; cd "$FV2_ASIC_ROOT"
S=ppa/$FV2_PPA/$IMPL/signoff/$1; T=$S/pvt/ocv$2; mkdir -p "$T/sta/sdc"
{ cat "$S/sdc/constraints_reviewed.sdc"; python3 -c "p=$2/100; print(f'set_timing_derate -early {1-p}\nset_timing_derate -late {1+p}')"; } > "$T/sta/sdc/constraints_reviewed.sdc"
for c in nom min max; do ln -f "$S"/runs/"$1"/*-openroad-rcx/$c/"$FV2_TOP".$c.spef "$T/sta/$c.spef"; done
ln -f "$S"/runs/"$1"/*-openroad-fillinsertion/"$FV2_TOP".odb "$T/edit.odb"
RUNDIR=$T bash "$H/early/pvt9.sh" "$1ocv" | tee "$S/pvt/ocv$2.txt"
