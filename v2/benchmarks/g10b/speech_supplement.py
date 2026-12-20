import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ROOT, V2, read, sha, save, clean, git
from g10b.runner import run

LABEL = "supplementary, not frozen"


def main():
    clean()
    g10 = V2 / "benchmarks/g10"
    reg = read(g10 / "registry.json")
    m = "kws10_primary_flat"
    scale = read(V2 / reg["models"][m])["input_scale"]
    out = ROOT / "speech_supplement"
    rows = [(c, name, h, u) for c, name, h, u in read(g10 / "run_order.json")["order"]
            if name == m and h == 256 and c in ("B6", "B7", "B10")]
    streams = {u: ROOT.parent / "test_streams" / f"{u}_{scale:.12g}.npy" for *_, u in rows}
    meta = dict(label=LABEL, commit=git("rev-parse", "HEAD"), evidence_class="SIM",
                streams={u: sha(p) for u, p in streams.items()})
    if (out / "meta.json").exists() and read(out / "meta.json") != meta:
        raise SystemExit("incompatible supplementary run")
    save(out / "meta.json", meta)
    for key in rows:
        run(out / "runs", reg, key, streams[key[-1]], True, LABEL)


if __name__ == "__main__":
    main()
