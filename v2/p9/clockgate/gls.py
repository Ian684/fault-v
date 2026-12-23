"""Gate-level speech run of a netlist of this item: run_gls.py of H2C, with two changes to the cell models.
1. Flops and latches get a delay of 0.1 ns. Without a delay, a flop on the free clock changes in the same time step as the rising edge
   behind a gating cell, and a gated flop can take the new value.
2. Flops and latches start at 0 or at 1 instead of X. These netlists keep the sync reset in the logic in front of the flop, and an X at
   power-up can stay an X there in three-valued simulation. Both starts must give the right result, and the proofs cover every state.
python -B gls.py <0|1> gate <work dir> <netlist>"""
from pathlib import Path
import sys
start = sys.argv.pop(1); assert start in ("0", "1")
p = Path(__file__).resolve().parents[2] / "asic/h2c/signoff/power/run_gls.py"
code = p.read_text(encoding="utf8")
a = '.replace("`default_nettype none", "`default_nettype wire")'
line = next(l for l in code.splitlines() if a in l)
assert code.count(a) == 1 and line.endswith(")")
new = line.replace(a, a + f'.replace("`UNIT_DELAY", "#0.1").replace("    reg Q;", "    reg Q;\\n    initial Q = 1\'b{start};")')
code = code.replace(line, new + f'; meta["flop_start"] = {start}; meta["flop_delay_ns"] = 0.1')
exec(compile(code, str(p), "exec"), {"__name__": "__main__", "__file__": str(p)})
