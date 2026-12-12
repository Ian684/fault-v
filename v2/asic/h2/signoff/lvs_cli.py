"""LibreLane with Magic.SpiceExtraction using H1's core-LVS extraction derivation (W24 h1_lvs_cli.py).

The pinned extract_spice.tcl plus the SRAM LEF -annotate line (declares the 125 SRAM ports on existing pin metal)
and a local extraction search path. The only difference from H1 is the LEF path (same file, sha256 ef451670...).
The derived script is written to /work/signoff_assets/extract_spice_core_lvs.tcl once; later runs must match it.
"""
from pathlib import Path
import hashlib, runpy, librelane
from librelane.steps import Step

source = Path(librelane.__file__).parent / 'scripts/magic/extract_spice.tcl'
text = source.read_text()
needle = 'read_pdk_spice\n'
assert text.count(needle) == 1
annotation = '''# Declare the validated 125 SRAM ports on existing pin metal; do not import new macros.
lef read /work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.antenna.lef -annotate
'''
modified = text.replace(needle, needle + annotation)
needle2 = 'cd $extdir\n'
assert modified.count(needle2) == 1
local = 'path search [list $extdir]\nputs "FAULTV_CORE_LVS_LOCAL_SEARCH=[path search]"\nflush stdout\n'
modified = modified.replace(needle2, needle2 + local)
target = Path('/work/signoff_assets/extract_spice_core_lvs.tcl')
if not target.exists():
    target.write_text(modified)
assert target.read_text() == modified
print('H2_CORE_LVS_EXTRACT_TCL', hashlib.sha256(modified.encode()).hexdigest(), flush=True)
Step.factory.get('Magic.SpiceExtraction').get_script_path = lambda self: str(target)
runpy.run_module('librelane', run_name='__main__')
