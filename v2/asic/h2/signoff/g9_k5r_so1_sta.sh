#!/bin/bash
# G9 k5r so1, timing part rerun. In the so1 chain gen_signoff_sdc.py stopped (rc 1) on k5r's netlist, so STA and IR were
# skipped. k5r has PnR cells the k5j-tuned walker did not accept: wire buffers (clkbuf_*) on the reset net, hold-delay
# cells (dlygate4sd3) between reset synchronizer stages, antenna diodes as extra "loads", and input paths up to 11 hops.
# The walker now accepts exactly those (tests 7/7; k5j output byte-identical to the previous version). This reruns the
# sdc -> sta_prep -> sta -> ir steps of run_signoff.sh on so1 and then the verdict with the chain's other step codes.
# Usage (WSL): bash g9_k5r_so1_sta.sh   (after the so1 chain has ended)
set -uo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; export FV2_ASIC_ROOT="$R"
impl=p860x590k5r; tag=so1; I=$R/ppa/$PPA/$impl; cd "$I" || exit 1
log=signoff/logs/${tag}_chain.log; say() { echo "$(date -Is) $*" | tee -a "$log"; }
end=$(grep -a "SIGNOFF_END" "$log" | tail -1); [ -n "$end" ] || { echo "so1 chain has not ended"; exit 1; }
code() { sed -n "s/.* $1=\([^ ]*\).*/\1/p" <<< "$end"; }
D=signoff/$tag; nl=("$D/runs/$tag/"*-openroad-fillinsertion/$TOP.nl.v)
sdc=1; sta_prep=skipped; sta=skipped; ir=skipped
rm -rf "$D/sdc"; (mkdir -p "$D/sdc" && python3 "$S/gen_signoff_sdc.py" "${nl[0]}" "$D/sdc") > "signoff/logs/${tag}_sdc2.log" 2>&1; sdc=$?
say "rerun sdc rc=$sdc"
if [ "$sdc" = 0 ]; then
  python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" --stage sta-ir >> "$log" 2>&1; sta_prep=$?
  if [ "$sta_prep" = 0 ]; then
    bash "$S/run_flow.sh" "$impl" "${tag}_sta" "$D/config_sta3.json" "$D/state_sta.json" /work/h1ref/sta310_cli.py 6000m 2; sta=$?
    say "rerun sta rc=$sta"
    bash "$S/run_flow.sh" "$impl" "${tag}_ir" "$D/config_ir.json" "$D/state_ir.json" /so/plain_cli.py 8000m 2; ir=$?
    say "rerun ir rc=$ir"
  fi
fi
say "SIGNOFF_END post=$(code post) sdc=$sdc sta_prep=$sta_prep sta=$sta ir=$ir view=$(code view) lvs_prep=$(code lvs_prep) lvs=$(code lvs) lvs_bad=$(code lvs_bad) fill=$(code fill) (timing rerun)"
exec python3 "$S/signoff_verdict.py" "$impl" "$tag" --root "$R" \
  --step post "$(code post)" --step sdc "$sdc" --step sta_prep "$sta_prep" --step sta "$sta" --step ir "$ir" \
  --step view "$(code view)" --step lvs_prep "$(code lvs_prep)" --step lvs "$(code lvs)" --step lvs_bad "$(code lvs_bad)" --step fill "$(code fill)"
