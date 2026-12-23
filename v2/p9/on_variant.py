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
    if test(root, "h2") != test(root, "h2t"):
        raise SystemExit("H2 and the variant differ in output words or counters")
    print("PASS", args[0])
else:
    sys.path.insert(0, str(path.parent))
    runpy.run_path(str(path), run_name="__main__")
