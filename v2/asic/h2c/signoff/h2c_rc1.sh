#!/usr/bin/env bash
# Usage: bash h2c_rc1.sh [signoff tag]. Timing violations are repair inputs.
set -euo pipefail
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
export FV2_ASIC_ROOT=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
RC=$(cd "$(dirname "$0")/../../h2/flow/rc" && pwd)
prev=${1-so1}
[[ $# -le 1 && $prev =~ ^[a-z0-9_]+$ ]] || { echo "Expected a signoff tag"; exit 2; }
cd "$FV2_ASIC_ROOT/ppa/$FV2_PPA/h2c_c4j"
post=signoff/$prev
odb=$(python3 "$RC/rc_state_h2.py" rc-input "$prev")
fill=("$post/runs/$prev/"*-openroad-fillinsertion/"$FV2_TOP.nl.v")
sta=("$post/runs/${prev}_sta/"*-openroad-staprepnr)
[[ ${#fill[@]} == 1 && -s ${fill[0]} && ${#sta[@]} == 1 && -d ${sta[0]} ]] ||
    { echo "Need one filled netlist and STA report directory"; exit 1; }
RC_IN_ODB=$odb RC_IN_STATE=$post/state_post.json RC_IN_NL=${fill[0]} RC_IN_STA=${sta[0]} \
    bash "$RC/run_rc_h2.sh" rc1
