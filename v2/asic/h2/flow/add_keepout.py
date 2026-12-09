"""G9 H2: add hard placement blockages to the anchored floorplan before global placement (run with openroad -python).
Usage: openroad -exit -python add_keepout.py <odb in/out> "x0 y0 x1 y1" [...]   (um)
Reason: p860x590 detailed routing plateaued at 160 (iter 44-50) and ECO rounds left 93 violations, all next to the
bottom-right corner of u_soc.u_dmem.banks[2] (980, 1890), where ~25 ordinary logic cells were packed (ADR to follow)."""
import sys, json, hashlib
from pathlib import Path
import odb
path = Path(sys.argv[1])
before = hashlib.sha256(path.read_bytes()).hexdigest()
db = odb.dbDatabase.create(); odb.read_db(db, str(path)); b = db.getChip().getBlock()
u = b.getDbUnitsPerMicron()
boxes = []
for spec in sys.argv[2:]:
    x0, y0, x1, y1 = [round(float(v) * u) for v in spec.split()]
    for i in b.getInsts():
        q = i.getBBox()
        if i.getMaster().getType() != "BLOCK" and i.isFixed() and q.xMin() < x1 and x0 < q.xMax() and q.yMin() < y1 and y0 < q.yMax():
            if not any(k in i.getMaster().getName() for k in ("tap", "decap", "fill")):
                raise SystemExit(f"fixed cell {i.getName()} inside keep-out {spec}")
    odb.dbBlockage_create(b, x0, y0, x1, y1)
    boxes.append(spec)
odb.write_db(db, str(path))
rep = {"odb": str(path), "sha256_before": before, "sha256_after": hashlib.sha256(path.read_bytes()).hexdigest(), "keepouts_um": boxes}
(path.parent.parent / "reports").mkdir(exist_ok=True)
(path.parent.parent / "reports" / "keepout.json").write_text(json.dumps(rep, indent=2) + "\n")
print("keep-outs added:", boxes, "blockages now", len(list(b.getBlockages())))
