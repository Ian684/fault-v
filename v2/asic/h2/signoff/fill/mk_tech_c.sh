#!/bin/bash
# Derive sky130A-GDS-dense-FOM-c.tech from H1's sky130A-GDS-dense-FOM-b.tech (which differs from the PDK tech only in the
# FOM pass-1 slot gap, 1600 -> 600). k5r so1 failed sliding density: FOM 185 windows (min 0.288 < 0.33; the failing
# windows sit over the 18 SRAM macros, where no fill can go, and FOM fill is also blocked by NSDM/PSDM in standard-cell
# rows), LI 1 window, MET5 22 windows (min 0.434 < 0.45). Two changes, nothing else:
#   1. FOM pass-2 slot gap 1320 -> 600 (same gap as pass 1), so small blank areas take fill;
#   2. MET5 fill keep-out from existing MET5: coarse 3.0 um -> 1.6 um (= sky130 met5 min spacing), medium 1.4+1.6 -> 0+1.6.
# Spacing is still screened afterwards by the BEOL interaction DRC, repair_fom_fill.py and check_full_fom_h2.py.
# Usage (WSL): bash mk_tech_c.sh
set -euo pipefail
A=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/signoff_assets; b=$A/sky130A-GDS-dense-FOM-b.tech; c=$A/sky130A-GDS-dense-FOM-c.tech
[ -e "$c" ] && { echo "exists: $c"; sha256sum "$c"; exit 0; }
python3 - "$b" "$c" <<'PY'
import sys
s = open(sys.argv[1]).read()
def sub(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)
sub(" templayer\tfomfill_pass2 topbox\n        slots   0 2500 1320 0 2500 1320 1360 0",
    " templayer\tfomfill_pass2 topbox\n        slots   0 2500 600 0 2500 600 1360 0")
sub(" templayer      obstruct_m5 ALLM5,PAD,MET5FILL,MET5BLOCK\n        grow    3000",
    " templayer      obstruct_m5 ALLM5,PAD,MET5FILL,MET5BLOCK\n        grow    1600")
sub(" templayer      obstruct_m5_medium ALLM5,PAD,MET5FILL,MET5BLOCK\n        grow    1400\n",
    " templayer      obstruct_m5_medium ALLM5,PAD,MET5FILL,MET5BLOCK\n")
open(sys.argv[2], 'w').write(s)
PY
diff "$b" "$c" || true; sha256sum "$b" "$c"
