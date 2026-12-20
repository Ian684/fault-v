import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ROOT, REG, cells, clean, read, save
from g10b.make_streams import build
from g10b.runner import run
from g10b.session import start, check_streams, exact


def gate(out, reg, verify=False):
    manifest = check_streams(reg, "tune")
    if verify and not (out / "meta.json").exists():
        raise SystemExit("missing gate")
    start(out, reg, manifest)
    summary = []
    for cfg, m, h in cells(reg):
        key = cfg, m, h, "gate"
        cell = f"{cfg}_{m}_{h}"
        rec = (read(out / f"{cell}_gate.json") if verify else
               run(out, reg, key, ROOT / "tune" / f"{m}.npy"))
        ok = exact(rec, key, 200, 100) and rec.get("stream_sha256") == manifest["files"][m]
        summary.append(dict(cell=cell, exact=ok, **{k: rec.get(k) for k in
                            ("status", "hops_checked", "hops_ok", "epoch_at")}))
        if not verify:
            save(out / "gate.json", summary)
    if not summary or not all(r["exact"] for r in summary) or read(out / "gate.json") != summary:
        raise SystemExit("gate failed or incomplete")
    print("PASS", len(summary))


if __name__ == "__main__":
    clean()
    reg = read(REG)
    if reg["frozen"]:
        raise SystemExit("already frozen")
    build("tune")
    gate(ROOT / "gate", reg)
