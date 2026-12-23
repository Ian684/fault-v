#!/usr/bin/env bash
# magic_controls.sh <precheck output dir> <result dir>: controls for the magic group of precheck.sh. Run in WSL after that group, needs 5 GB, about a minute.
#   magic_controls.tcl   areas with a drawn spacing error and with missing tap diffusion: must be found
#   magic_real_sram.tcl  every place that the official report lists, again with the real layout of the SRAM instead of the PDK's abstract
set -euo pipefail
W=$(cd "$(dirname "$0")" && pwd); R=~/fv2_asic; P=$(realpath "$1"); mkdir -p "$2"; O=$(realpath "$2")
IMG=$(sed -n "s/^image='\(.*\)'/\1/p" "$W/../../../h2/signoff/run_signoff.sh"); PDK=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A | head -1)
# the places of the official report, 4 um around each error, and the rules that it names
REP=$P/magic/outputs/reports/magic_drc_check.drc.report
AREAS=$(awk 'NF==4 && $1+0==$1 {k=int($1)-4" "int($2)-4" "int($3)+5" "int($4)+5; if(!(k in s)){s[k]; printf "%s%s", c, k; c=","}}' "$REP")
mapfile -t RULES < <(awk 'NR>1 && !/^-+$/ && !/INFO/ && NF && !(NF==4 && $1+0==$1)' "$REP" | sort -u)
run() { docker run --rm --name "fv2h2c-$1" --network none --pull never --user "$(id -u):$(id -g)" --memory=4g --cpus=1 -v "$R/$PDK:/pdkroot/sky130A:ro" -v "$P/project/gds:/gds:ro" -v "$W:/w:ro" -v "$O:/out" -e AREAS="$AREAS" \
  -e MAGTYPE=mag -e PDK_ROOT=/pdkroot -e PDKDIR=/pdkroot/sky130A -e GDS=/gds/user_project_wrapper.gds -e OUT="/out/$1.tsv" -e HOME=/tmp -w /tmp "$IMG" \
  magic -noconsole -dnull -rcfile /pdkroot/sky130A/libs.tech/magic/sky130A.magicrc "/w/$1.tcl" > "$O/$1.log" 2>&1 < /dev/null; }
run magic_controls & a=$!; if [ -n "$AREAS" ]; then run magic_real_sram; fi; wait $a
cat "$O"/magic_*.tsv
n() { cat "$O"/magic_*.tsv | awk -F'\t' -v c="$1" -v r="$2" '$1==c && (r=="" || index($4,r)) {s+=$3} END {print s+0}'; }
[ "$(n clean '')" = 0 ] && [ "$(n spacing met5.2)" -gt 0 ] && [ "$(n latchup LU.2)" -gt 0 ] && [ "$(n latchup LU.3)" -gt 0 ] && echo "OK clean areas are clean, spacing and latch-up faults are found"
[ -n "$AREAS" ] || exit 0
for r in "${RULES[@]}"; do echo "real SRAM, same places: $(n real "$r") errors of $r"; done
[ "$(n real_control met4.5b)" -gt 0 ] && echo "OK the control beside the real SRAM is found"
