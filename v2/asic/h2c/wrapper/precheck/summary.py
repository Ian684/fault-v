"""summary.py <precheck dir>: one table from the groups' logs. Checks that did not run stay visible as NOT_RUN."""
import collections
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

out = Path(sys.argv[1])
names = {"Top Cell": "topcell_check", "Illegal Cellname": "illegal_cellname_check", "OpenRAM SRAM": "openram_sram_check", "ROM Image": "rom_image_check",
         "Spike Check": "spike_check", "XOR": "xor", "Klayout FEOL": "klayout_feol", "Klayout BEOL": "klayout_beol", "Klayout Offgrid": "klayout_offgrid",
         "Klayout Metal Density": "klayout_met_min_ca_density", "Klayout Pin Label": "klayout_pin_label_purposes_overlapping_drawing",
         "Klayout ZeroArea": "klayout_zeroarea", "LVS": "lvs", "OEB": "oeb", "Magic DRC": "magic_drc"}
result = {v: dict(status="NOT_RUN") for v in names.values()}
result["oeb"]["reason"], result["magic_drc"]["reason"] = "needs cvc_rv", "optional check"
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
for f in out.glob("*/outputs/reports/klayout_*_check.xml"):  # which rule, in which cell: markers of the SRAM macro are not markers of the routing
    items = collections.Counter((i.findtext("category").strip("'"), i.findtext("cell")) for i in ET.parse(f).getroot().iter("item"))
    if items:
        result[f.stem.removesuffix("_check")].update(markers=sum(items.values()), by_rule_and_cell=[[*k, n] for k, n in items.most_common()],
                                                     all_inside_sram_macro=all(re.match(r"sky130_(sram_2kbyte_1rw1r_32x512_8|fd_bd_sram__)", k[1]) for k in items))
for f in out.glob("*/logs/cvc.log"):  # electrical rule check, reported by the lvs group but not part of its verdict
    counts = {k.strip(): int(n) for k, n in re.findall(r"^CVC: ([^:]+):\s+(\d+)$", f.read_text(errors="replace").split("CVC: Error Counts")[-1], re.M)}
    result["lvs"]["electrical_rule_check"] = dict(total=counts["Total"], findings={k: n for k, n in counts.items() if n and k != "Total"})
for f in out.glob("*/logs/*_check.total"):
    result.setdefault("counts", {})[f.stem.removesuffix("_check")] = f.read_text().strip()
result["passed"] = sorted(k for k, v in result.items() if isinstance(v, dict) and v.get("status") == "PASS")
result["not_passed"] = sorted(k for k, v in result.items() if isinstance(v, dict) and v.get("status") in ("FAIL", "NOT_RUN"))
(out/"precheck.json").write_text(json.dumps(result, indent=1)+"\n")
print(json.dumps(result, indent=1))
