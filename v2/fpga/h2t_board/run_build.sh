#!/bin/bash
# H2T: one board build (copy of g8_board/run_build.sh) in its own working directory (parallel-safe). Usage: run_build.sh <tag> <MHz> <core> [K:V ...]
here="$(cd "$(dirname "$0")" && pwd)"
tag=$1
mkdir -p "$here/wd/$tag" && cd "$here/wd/$tag" || exit 1
rm -rf "$here/proj/$tag" "$here/out/$tag"
/d/Xilinx/Vivado/2022.2/bin/vivado.bat -mode batch -nojournal -log "$here/vivado_$tag.log" -source "$here/build_h2t.tcl" -tclargs "$@" > /dev/null 2>&1
grep -a "^H2T BUILD" "$here/vivado_$tag.log" || { echo "H2T BUILD $tag: NO RESULT"; grep -a "ERROR" "$here/vivado_$tag.log" | head -5; }
