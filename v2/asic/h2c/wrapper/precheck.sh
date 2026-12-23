#!/usr/bin/env bash
# precheck.sh <implementation dir under ~/fv2_asic> <sign-off tag> [group ...]: ChipFoundry's precheck (cf_precheck, unchanged source) on the
# wrapper GDS of a sign-off run, without its Docker image. Run in WSL. Groups run at the same time, JOBS (2) at once, each in its own container.
# OUT=<dir> writes to another place than <impl>/signoff/<tag>/precheck.
# Two inputs differ from ChipFoundry's own run:
#   xor           the reference frame is the wrapper GDS of their caravel_user_project template (user_project_wrapper_empty.gds is not here);
#                 the check erases everything inside the die on both sides first
#   gpio_defines  same rules through iverilog's preprocessor (precheck/gpio_defines.py), pyverilog is not here
# oeb and the electrical rule check inside lvs need cvc_rv (CVC, built by precheck/build_cvc.sh). Without it oeb is left out and both count as NOT_RUN.
# The netlist comparison alone decides the lvs group, by ChipFoundry's own rule; findings of the electrical rule check are counted in precheck.json.
set -uo pipefail
W=$(cd "$(dirname "$0")" && pwd); R=~/fv2_asic; I=$R/$1; tag=$2; shift 2; O=${OUT:-$I/signoff/$tag/precheck}; T=~/fv2_tools/src
CVC=${CVC:-$R/cvc/bin/cvc_rv}
IMG=$(sed -n "s/^image='\(.*\)'/\1/p" "$W/../../h2/signoff/run_signoff.sh")
PDK=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); top=user_project_wrapper
declare -A G=(
  [quick]="topcell_check illegal_cellname_check openram_sram_check rom_image_check spike_check"
  [xor]="xor" [feol]="klayout_feol" [beol]="klayout_beol"
  [small]="klayout_offgrid klayout_met_min_ca_density klayout_pin_label_purposes_overlapping_drawing klayout_zeroarea" [lvs]="lvs"
  [magic]="--magic-drc magic_drc" )  # optional in ChipFoundry's own run and not in the default list below
[ ! -x "$CVC" ] || G[lvs]="lvs oeb"  # oeb reads the netlist that lvs extracted
[ $# -gt 0 ] || set -- quick xor small feol beol lvs
gds=$(ls "$I/signoff/$tag/runs/$tag/"*-klayout-streamout/$top.gds) || exit 1
pnl=$(ls "$I/signoff/$tag/runs/$tag/"*-openroad-fillinsertion/$top.pnl.v) || exit 1
P=$O/project; mkdir -p "$P"/{gds,verilog/gl,verilog/rtl,lvs/$top} "$O/caravel/gds" "$O/bin"
ln -f "$gds" "$P/gds/$top.gds"; ln -f "$pnl" "$P/verilog/gl/$top.v"
cp "$W/user_defines.v" "$P/verilog/rtl/"; cp "$W/precheck/lvs_config.json" "$P/lvs/$top/"
cp "$W/precheck/bin/"* "$O/bin/"; chmod +x "$O/bin/"*; for t in awk gawk sed cmp diff perl; do ln -sf host "$O/bin/$t"; done
if [ -x "$CVC" ]; then cp "$CVC" "$O/bin/cvc_rv.bin"; else rm -f "$O/bin/"cvc_rv*; fi
# The LVS scripts start with #!/bin/bash; the image only has /bin/sh.
mkdir -p "$O/rootbin"; for t in bash sh; do ln -sfn /root/.nix-profile/bin/bash "$O/rootbin/$t"; done
{ sha256sum "$gds" "$pnl" "$T/caravel_user_project_chipfoundry/gds/$top.gds" "$P/verilog/rtl/user_defines.v" "$P/lvs/$top/lvs_config.json"
  [ ! -x "$CVC" ] || sha256sum "$CVC"; git -C "$T/mpw_precheck_chipfoundry" rev-parse HEAD; git -C "$T/mpw_precheck_chipfoundry" status --porcelain; } > "$O/inputs.txt"
box() { # <name> <memory> <cpus> <command...>
  local n=$1 m=$2 c=$3; shift 3
  docker run --rm --name "fv2h2c-pc-$tag-$n" --network none --pull never --user "$(id -u):$(id -g)" --memory="$m" --cpus="$c" \
    -v "$R/$PDK:/pdkroot/sky130A:ro" -v "$P:/project" -v "$O:/out" -v "$O/bin:/pcbin:ro" -v "$T/mpw_precheck_chipfoundry/src:/pc:ro" -v "$W:/w:ro" -v "$O/rootbin:/bin:ro" \
    -v "$T/caravel_user_project_chipfoundry/gds/$top.gds:/golden/gds/${top}_empty.gds:ro" -v /usr:/host:ro \
    -e PYTHONPATH=/pc:/w/precheck/stub -e PYTHONDONTWRITEBYTECODE=1 -e PYTHON_CPU_COUNT="$c" -e HOME=/tmp -w /out "$IMG" "$@"; }
one() { # <group>
  local g=$1 r m=${MEM:-9g} c=${CPUS:-4}; [ "$g" != quick ] || m=4g
  rm -rf "$O/$g"; mkdir -p "$O/$g"
  # shellcheck disable=SC2086
  box "$g" "$m" "$c" bash -c 'export PATH=$PATH:/pcbin; exec python3 -m cf_precheck -i /project -p /pdkroot/sky130A -c /golden -o "$@"' - "/out/$g" ${G[$g]} \
    > "$O/$g/console.txt" 2>&1; r=$?
  echo "$(date -Is) $g rc=$r"; grep -E "PASS|FAIL" "$O/$g/console.txt" | grep -E "^ *\[" ; }
box gpio 1g 1 python3 /w/precheck/gpio_defines.py /pc/cf_precheck /project/verilog/rtl/user_defines.v /out/gpio_defines.report | tee "$O/gpio_defines.txt"
for g in "$@"; do
  while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-2}" ]; do wait -n; done
  one "$g" &
done
wait
python3 "$W/precheck/summary.py" "$O"
