"""Count merged Verilator Coverage-3 points, excluding bench and SRAM model."""
import csv
from collections import Counter
from pathlib import Path

counts = Counter()
with open("merged.dat") as src, open("unhit.csv","w",newline="") as dst:
    if next(src).strip() != "# SystemC::Coverage-3":
        raise ValueError("expected Verilator Coverage-3")
    out = csv.writer(dst)
    out.writerow(["source","kind","line","column","object","scope"])
    for row in src:
        key, value = row.rstrip().rsplit(" ",1)
        attrs = dict(part.split("\x02",1) for part in key[3:-1].split("\x01") if part)
        name = Path(attrs["f"]).name
        if name in ("tb_core3.sv","model.v"):
            continue
        kind = attrs["page"].split("/")[0].removeprefix("v_")
        for file in (name,"TOTAL"):
            counts[file,kind,"total"] += 1
            counts[file,kind,"hit"] += int(int(value)>0)
        if not int(value):
            out.writerow([name,kind,attrs["l"],attrs["n"],attrs["o"],attrs["h"]])

print("source | line | branch | toggle")
print("---|---|---|---")
for file in sorted({k[0] for k in counts},key=lambda n:(n=="TOTAL",n)):
    fields = [file]
    for kind in ("line","branch","toggle"):
        hit, total = (counts[file,kind,k] for k in ("hit","total"))
        fields.append(f"{hit}/{total} ({100*hit/total:.1f}%)" if total else "-")
    print(" | ".join(fields))
