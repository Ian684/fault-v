"""Reuse H2T unittest scoreboards and compare ISA retirements to the ISS."""
import json
import re
import sys
import unittest
from pathlib import Path

from functional import rows

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"h2t"))
import core, core2, core3, core4, core5, isa_diff
from cert_head import Head

root = Path(sys.argv[1])
log = (root/"directed/sim.log").read_text()
tests = unittest.TestSuite()
for mod in (core, core2, core3, core5):
    mod.rows, mod.logs, mod.final = {}, {}, {}
    for name in mod.images:
        key = mod.__name__+"_"+name
        mod.rows[name] = list(rows(root/"directed"/(key+".trace")))
        part = log.split("BEGIN "+key+"\n")[1].split("BEGIN ")[0]
        mod.logs[name] = part
        halt = re.search(r"^HALT (.*)", part, re.M)[1].split()
        mod.final[name] = [int(halt[0])] + [int(v,16) for v in halt[1:]]
    tests.addTests(unittest.defaultTestLoader.loadTestsFromModule(mod))
names = json.loads((root/"meta.json").read_text())["images"]["cert"]
core4.check_traces(root/"cert", names)
tests.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(core4.Stage4))
tests.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Head))
result = unittest.TextTestRunner(verbosity=2).run(tests)

total = 0
with (root/"isa/images.txt").open() as images:
    for name in json.loads((root/"meta.json").read_text())["images"]["isa"]:
        key, ni, nd, *_ = next(images).split()
        words = [int(next(images),16) for _ in range(int(ni)+int(nd))]
        iss = isa_diff.ISS(words[:int(ni)]).run()
        exp = [(pc, ins, rd, val) for pc,ins,rd,val,_ in iss.trace if ins != core.EBREAK]
        actual = list(rows(root/"isa"/(key+".trace")))
        if (key != name or iss.halt_cause != "ebreak" or actual[-1][11:13] != [1,3]
                or [(r[1],r[2],r[4],r[5]) for r in actual[:-1]] != exp):
            raise ValueError(name)
        total += len(exp)
print(f"ISS matched {total} retirements")
sys.exit(not result.wasSuccessful())
