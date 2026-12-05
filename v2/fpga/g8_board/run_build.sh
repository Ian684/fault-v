#!/bin/bash
# G8: one board build in its own working directory (parallel-safe). Usage: run_build.sh <tag> <MHz> <core> [K:V ...]
here="$(cd "$(dirname "$0")" && pwd)"
tag=$1
mkdir -p "$here/wd/$tag" && cd "$here/wd/$tag" || exit 1
rm -rf "$here/proj/$tag" "$here/out/$tag"
/d/Xilinx/Vivado/2022.2/bin/vivado.bat -mode batch -nojournal -log "$here/vivado_$tag.log" -source "$here/build.tcl" -tclargs "$@" > /dev/null 2>&1
grep -a "^G8 BUILD" "$here/vivado_$tag.log" || { echo "G8 BUILD $tag: NO RESULT"; grep -a "ERROR" "$here/vivado_$tag.log" | head -5; }
