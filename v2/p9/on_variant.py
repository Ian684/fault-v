"""One unchanged H2T test script on a P9 variant: python -B v2/p9/on_variant.py <item> <script in verify/h2t> [arguments]
`run.sources("h2t")` is the only list of H2T files that the scripts use; here it returns the variant."""
import runpy
import sys
from pathlib import Path

import common
from common import h2t_run

item, script, args = sys.argv[1], sys.argv[2], sys.argv[3:]
h2 = h2t_run.sources("h2")
variant = h2t_run.sources("h2t") if item == "h2t" else common.h2t_sources(common.P9 / item / "rtl")      # h2t: unchanged, for the reference
h2t_run.sources = lambda target: list(variant if target == "h2t" else h2)
path = common.V2 / "verify/h2t" / script
sys.argv = [str(path), *args]
if script == "run.py":                   # its main part, with the list above
    root = h2t_run.receipt(args[0])
    test = getattr(h2t_run, args[0])
    old, new = test(root, "h2"), test(root, "h2t")
    if item == "pipeline" and args[0] in ("soc", "cert"):       # another number of cycles is the point of this core: compare the values and their order only
        old, new = ([w.split()[0::2] for w in (v[0] if args[0] == "soc" else v) if not w.startswith("END")] for v in (old, new))
        print("values compared:", len(old), len(new))
    if old != new:
        raise SystemExit("H2 and the variant differ in output words or counters")
    print("PASS", args[0])
else:
    sys.path.insert(0, str(path.parent))
    if item == "pipeline" and script == "core.py":           # it asks for words ahead of the program counter: what counts is that none from outside is executed
        import suites
        build, old = suites.build, "dut.imem_req_valid && dut.pc>=32'h4000"

        def with_prefetch(work, bench, *extra):
            text = bench.read_text()
            assert text.count(old) == 1
            (Path(work) / bench.name).write_text(text.replace(old, "dut.retire_valid && dut.retire_pc>=32'h4000"))
            build(work, Path(work) / bench.name, *extra)
        suites.build = with_prefetch
    runpy.run_path(str(path), run_name="__main__")
