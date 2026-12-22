"""summary.py <precheck dir>: one table from the groups' logs. Checks that did not run stay visible as NOT_RUN."""
import json
from pathlib import Path
import re
import sys

out = Path(sys.argv[1])
names = {"Top Cell": "topcell_check", "Illegal Cellname": "illegal_cellname_check", "OpenRAM SRAM": "openram_sram_check", "ROM Image": "rom_image_check",
         "Spike Check": "spike_check", "XOR": "xor", "Klayout FEOL": "klayout_feol", "Klayout BEOL": "klayout_beol", "Klayout Offgrid": "klayout_offgrid",
         "Klayout Metal Density": "klayout_met_min_ca_density", "Klayout Pin Label": "klayout_pin_label_purposes_overlapping_drawing",
         "Klayout ZeroArea": "klayout_zeroarea", "LVS": "lvs"}
result = {v: dict(status="NOT_RUN") for v in names.values()}
result["oeb"] = dict(status="NOT_RUN", reason="needs cvc_rv")
gpio = (out/"gpio_defines.txt").read_text().split()
result["gpio_defines"] = dict(status=gpio[1], note="same rules, iverilog preprocessor instead of pyverilog")
for f in sorted(out.glob("*/console.txt")):
    lines = f.read_text(errors="replace").splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"\s*\[\s*\d+/\d+\] (.+?) \.+ (PASS|FAIL)\s+\(([\d.]+)s\)", line)
        if m:
            r = result[names[m[1]]] = dict(status=m[2], seconds=float(m[3]))
            detail = []
            for x in lines[i+1:i+4]:
                if re.match(r"\s*\[|\s*$", x):
                    break
                detail.append(x.strip())
            if m[2] == "FAIL" and detail:
                r["detail"] = " ".join(detail)[:300]
for f in out.glob("*/logs/*_check.total"):
    result.setdefault("counts", {})[f.stem.removesuffix("_check")] = f.read_text().strip()
result["passed"] = sorted(k for k, v in result.items() if isinstance(v, dict) and v.get("status") == "PASS")
result["not_passed"] = sorted(k for k, v in result.items() if isinstance(v, dict) and v.get("status") in ("FAIL", "NOT_RUN"))
(out/"precheck.json").write_text(json.dumps(result, indent=1)+"\n")
print(json.dumps(result, indent=1))
