"""SDC step of the wrapper's sign-off chain (SDC_GEN of run_signoff.sh): wrapper.sdc unchanged, plus the per-corner report script.

wrapper_sdc.py <filled netlist> <out dir>      env CORE_ENDPOINTS: sdc/endpoints.json of the signed core (gen_signoff_sdc.py)
io_in has no input delay, so the synchronizers' first stages need no exception. The core keeps its cell names in the wrapper; every
synchronizer flop found in the core must be in the wrapper netlist, and so must the four flops of the release pipe.
"""
import json
import os
from pathlib import Path
import re
import shutil
import sys

netlist, out = Path(sys.argv[1]).read_text(), Path(sys.argv[2])
core = json.loads(Path(os.environ["CORE_ENDPOINTS"]).read_text())
r = core["reset_chain"]
pairs = [(r[0], r[1]), (r[1], r[2])]+[(v["first"], v["second"]) for v in core["inputs"].values()]
pairs += [(f"wrap_release_{i}", f"wrap_release_{i+1}") for i in range(3)]
flops = set(re.findall(r"^\s*sky130_fd_sc_hd__df\w+ (\S+) \(", netlist, re.M))
missing = {n for p in pairs for n in p}-flops
assert not missing, missing
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(Path(__file__).with_name("wrapper.sdc"), out/"constraints_reviewed.sdc")
(out/"timing_extra.tcl").write_text(f"""source /work/h1ref/propagate_clock.tcl
puts "FAULTV_SYNCHRONIZER_PATHS_CURRENT_CORNER"
foreach {{a z}} {{{' '.join(n for p in pairs for n in p)}}} {{
    report_checks -from [get_pins $a/Q] -to [get_pins $z/D] -path_delay min_max -format full_clock_expanded -digits 6
}}
puts "FAULTV_PULSE_PERIOD_CHECKS"
report_check_types -min_pulse_width -min_period -violators -digits 6
puts "FAULTV_REVIEWED_TIMING_COMPLETED"
""")
(out/"endpoints.json").write_text(json.dumps(dict(source=os.environ["CORE_ENDPOINTS"], pairs=pairs), indent=1)+"\n")
print("WRAPPER_SDC_READY", len(pairs), "synchronizer pairs")
