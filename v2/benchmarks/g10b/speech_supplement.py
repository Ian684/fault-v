import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ROOT, V2, read, sha, save, clean, git
from g10b.runner import run

LABEL = "supplementary, not frozen"


def main():
    # --units N: owner decision 2026-12-21, the full 90 cells take about 100 h (B6 2.8 h/cell). Keep the first N
    # distinct units in G10 run order (not chosen by result), all three configs, into speech_supplement_subset/.
    # Cells already finished in speech_supplement/ are reused when their stream hash matches.
    n = int(sys.argv[sys.argv.index("--units") + 1]) if "--units" in sys.argv else None
    clean()
    g10 = V2 / "benchmarks/g10"
    reg = read(g10 / "registry.json")
    m = "kws10_primary_flat"
    scale = read(V2 / reg["models"][m])["input_scale"]
    out = ROOT / "speech_supplement"
    rows = [(c, name, h, u) for c, name, h, u in read(g10 / "run_order.json")["order"]
            if name == m and h == 256 and c in ("B6", "B7", "B10")]
    if n is not None:
        units = list(dict.fromkeys(u for *_, u in rows))[:n]
        rows = [r for r in rows if r[-1] in units]
        out = ROOT / "speech_supplement_subset"
    streams = {u: ROOT.parent / "test_streams" / f"{u}_{scale:.12g}.npy" for *_, u in rows}
    meta = dict(label=LABEL, commit=git("rev-parse", "HEAD"), evidence_class="SIM",
                streams={u: sha(p) for u, p in streams.items()})
    if n is not None:
        meta.update(subset_units=n, cells=len(rows), note="first N units in G10 run order; owner decision 2026-12-21")
        full = ROOT / "speech_supplement" / "runs"
        (out / "runs").mkdir(parents=True, exist_ok=True)
        for c, name, h, u in rows:
            src = full / f"{c}_{name}_{h}_{u}.json"
            dst = out / "runs" / src.name
            if src.exists() and not dst.exists() and read(src).get("stream_sha256") == meta["streams"][u]:
                dst.write_bytes(src.read_bytes())
    if (out / "meta.json").exists() and read(out / "meta.json") != meta:
        raise SystemExit("incompatible supplementary run")
    save(out / "meta.json", meta)
    for key in rows:
        run(out / "runs", reg, key, streams[key[-1]], True, LABEL)


if __name__ == "__main__":
    main()
