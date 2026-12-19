#!/bin/bash
# Pre-signoff rehearsal on k5j's 0-DRC route (antenna NOT clean): post stage only. Results are not G9 evidence.
set -u
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/$PPA/p860x590k5j
python3 "$S/prepare_post.py" p860x590k5j "$I/runs/h2_route/06-openroad-detailedrouting/state_out.json" \
  /work/ppa/$PPA/p860x590k5j/inputs/k5j_drt0_frozen.odb dry_post --dry || exit 1
nice -n 10 bash "$S/run_flow.sh" p860x590k5j dry_post signoff/dry_post/config_post.json signoff/dry_post/state_post.json /so/plain_cli.py 9000m 4
echo "exit $?"
