#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
repo=$PWD
here=$PWD/v2/verify/coverage
out=$(../venv/Scripts/python.exe -B v2/verify/coverage/prepare.py | tr -d '\r' | tail -1)
echo "$out"
cd "$out"
exec > >(tee run.log) 2>&1
ulimit -v 3300000
obj=$(mktemp -d)
trap 'rm -rf -- "$obj"' EXIT
verilator --version
mapfile -t files < sources.txt
cat > "$obj/main.cpp" <<'CPP'
#include "Vtb_core3.h"
#include "verilated_cov.h"
int main(int argc, char** argv) {
    VerilatedContext ctx;
    ctx.threads(1);
    ctx.commandArgs(argc,argv);
    Vtb_core3 top(&ctx);
    while (!ctx.gotFinish()) {
        top.eval();
        if (!top.eventsPending()) break;
        ctx.time(top.nextTimeSlot());
    }
    top.final();
    ctx.coveragep()->write("coverage.dat");
    return !ctx.gotFinish();
}
CPP
verilator --cc --exe --build --timing --coverage --top-module tb_core3 -Wno-fatal \
    --Mdir "$obj" -j 1 -CFLAGS -O0 -MAKEFLAGS OPT_FAST=-O0 "${files[@]}" "$obj/main.cpp" >build.log 2>&1 || { tail -30 build.log; exit 1; }
for batch in directed isa; do
    (cd "$batch"; "$obj/Vtb_core3" >sim.log; grep COMPLETE sim.log)
done
verilator_coverage --write merged.dat directed/coverage.dat isa/coverage.dat
verilator_coverage --annotate annotated --annotate-min 1 --annotate-all merged.dat
python3 "$here/code_points.py" | tee code.md
python3 "$here/functional.py" . | tee functional.md
cd "$repo"
../venv/Scripts/python.exe -B v2/verify/coverage/check.py "${out#"$repo/"}" 2>&1 | tee "$out/check.log"
