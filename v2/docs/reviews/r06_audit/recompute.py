"""Read-only R06 review. Standard library only. Use -B, without -O."""
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, geometric_mean

E = Path(__file__).resolve().parents[3] / "evidence"
G = E / "g10"
RAW = E / "runs/g10_frozen_20261210T085408Z_e2cd0de/runs"
BOARD = G / "board/20261212T102658Z"
W24 = Path("E:/Codex/Fault_V_W24_Transfer/work/fault-v-asic/ppa/formal_h1/H0_H1_PPA_Report.md")
PRIMARY = ("kws10_primary_flat", 256)
EXTERNAL = "B0 B1 B2 B3 B4 B5P B5".split()
PAIRS = [("B6", "B7"), ("B7", "B10"), ("B6", "B10"), ("B10", "B9"),
         ("B7", "B9"), ("B6", "B8")] + [(b, "B10") for b in EXTERNAL]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(folder, manifest):
    seen = set()
    for line in manifest.read_text().splitlines():
        sha, name = line.split(" *")
        data = (folder / name).read_bytes()
        assert name not in seen and digest(data) == sha, name
        seen.add(name)
        yield name, data


def cell(r):
    return r["model"], r["hop"]


def index(rows):
    out = {cell(r): r for r in rows}
    assert len(out) == len(rows)
    return out


def rebuild():
    records = defaultdict(dict)
    scheduled = defaultdict(set)
    counts = Counter()
    files = set()
    for name, data in verified(RAW, G / "records.sha256"):
        r = json.loads(data)
        b, u = r["config"], r["unit"]
        assert name == f"{b}_{r['model']}_{r['hop']}_{u}.json"
        files.add(name)
        scheduled[b, cell(r)].add(u)
        counts[r["status"]] += 1
        if r["status"] == "OK":
            assert r["evidence_class"] == "SIM" and r["exact"] is True
            assert r["hops_checked"] == r["hops_ok"] == len(r["l2"]) > 3
            assert r.get("epoch_at") is None
            r["warm"] = median(r["l2"][3:])
            records[b, cell(r)][u] = r
    assert files == {p.name for p in RAW.glob("*.json")}
    assert counts == dict(OK=1356, REJECTED_CAPACITY=330, NOT_APPLICABLE=306)
    print(len(files), counts)
    ratios = {}
    for a, b in PAIRS:
        for c in sorted({c for _, c in records}):
            x, y = records.get((a, c)), records.get((b, c))
            if not x or not y:
                continue
            assert x.keys() == y.keys()
            assert len(x) == {"pu3": 6, "f9": 9, "kws10": 30}[c[0].split("_")[0]]
            paired = {u: x[u]["warm"] / y[u]["warm"] for u in x}
            if "--units" in sys.argv:
                for u in sorted(paired):
                    print(a, b, *c, u, x[u]["warm"], y[u]["warm"], paired[u])
            if c == PRIMARY:
                print(a, b, "primary L2", median(paired.values()), "paired L3",
                      median(median(x[u]["l3"][3:])/median(y[u]["l3"][3:]) for u in x))
            ratios[a, b, c] = median(paired.values()), len(paired)
    for b in ("B6", "B7", "B10"):
        rows = records[b, PRIMARY].values()
        print(b, "primary MACs, L3", *(median(median(r[k][3:]) for r in rows)
                                         for k in ("macs", "l3")))
    return records, ratios, scheduled


errors = []
deviations = []


def check(where, expected, published):
    if expected is None or published is None:
        if expected != published:
            errors.append((where, expected, published))
        return
    delta = abs(published / expected - 1) if expected else abs(published)
    deviations.append(delta)
    if delta > 0.001:
        errors.append((where, expected, published, delta))


def compare(ratios, scheduled):
    s = json.loads((G / "summary.json").read_bytes())
    ab = json.loads((E / "r06/ablation.json").read_bytes())
    assert digest((G / "summary.json").read_bytes()) == ab["input"]["sha256"]
    assert digest((E.parent / "benchmarks/g10/analyze.py").read_bytes()) == s["analysis_sha256"] == ab["input"]["analysis_sha256"]
    groups = list(ab["factors"].values()) + list(ab["external_to_B10"].values())
    assert len(groups) == len(PAIRS)
    for a, b in PAIRS:
        group, = [g for g in groups if (g["base"], g["cand"]) == (a, b)]
        cells = {c: v for (x, y, c), (v, n) in ratios.items() if (x, y) == (a, b)}
        published = [p for p in s["pairs"] if (p["base"], p["cand"]) == (a, b) and p["metric"] == "l2"]
        grid = {c for x, c in scheduled if x == a and (b, c) in scheduled}
        assert index(published).keys() == grid
        for p in published:
            c = cell(p)
            units = scheduled[a, c]
            assert units == scheduled[b, c] and len(units) == p["n_units"]
            assert set(p["failed_or_missing"]) == (set() if c in cells else units)
            assert p["n_ok"] == ratios.get((a, b, c), (None, 0))[1]
            if c in cells and "ci95" in p:
                assert p["ci95"] == index(group["cells"])[c]["ci95"]
        for source, rows in [("G10", [p for p in published if p.get("median") is not None]),
                             ("R06", group["cells"])]:
            assert index(rows).keys() == cells.keys(), (source, a, b)
            for r in rows:
                c = cell(r)
                v, n = ratios[a, b, c]
                assert n == r["n_units"] == r["n_ok"] and r["limited"] == (n < 30)
                check((source, a, b, c), v, r["median"])
        for tag in ("registered", "all"):
            values = [v for c, v in cells.items() if tag == "all" or c[0].startswith("kws10")]
            assert len(values) == group[tag]["n_cells"]
            stats = {}
            for key, fn in [("geomean", geometric_mean), ("min", min), ("max", max)]:
                stats[key] = fn(values) if values else None
                check((a, b, tag, key), stats[key], group[tag][key])
            if values:
                print(a, b, tag, len(values), *stats.values())
    dec = index(ab["decomposition"])
    assert dec.keys() == {c for a, b, c in ratios if (a, b) == PAIRS[0]}
    for c, row in dec.items():
        x, y, z = [ratios[a, b, c][0] for a, b in PAIRS[:3]]
        share = math.log(x, z)
        for k, v in dict(reuse=x, hw=y, direct=z, product=x*y, share_of_log_gain_from_reuse=share).items():
            check((c, k), v, row[k])
        print(c, "HW, product, direct, relative residual %, share %", y, x*y, z, 100*(x*y/z-1), 100*share)
    print("paired cells", len(ratios), "max relative deviation", max(deviations))


def capacity(ratios):
    sc = json.loads((E / "r06/same_capacity.json").read_bytes())
    if W24.exists():
        assert digest(W24.read_bytes()) == sc["H1"]["report_sha256"]
        print("W24 hash matched")
    else:
        print("W24 unavailable")
    for chip, inputs in [("H1", (7945990, 437062, 33.834, 32.569)),
                         ("H2", (2644*3607, 888000, 42.176, 40.589))]:
        assert inputs == tuple(sc[chip][k] for k in ("die_um2", "stdcell_um2", "power_mW_active", "power_mW_idle"))
    power, area = 42.176/33.834, 2644*3607/7945990
    assert round(power, 4) == sc["power_ratio_H2_over_H1"]
    assert round(area, 4) == sc["die_area_ratio_H2_over_H1"]
    for b in EXTERNAL[:3]:
        group = sc["baselines"][b]
        rows = index(group["cells"])
        assert rows.keys() == {c for x, y, c in ratios if (x, y) == (b, "B10")}
        for metric, scale in [("cycle_ratio", 1), ("energy_ratio", power), ("work_per_die_area_ratio", area)]:
            values = []
            for c, r in rows.items():
                v, n = ratios[b, "B10", c]
                assert n == r["n_ok"]
                values.append(v / scale)
                check((b, c, metric), v / scale, r[metric])
            print(b, metric, geometric_mean(values), min(values), max(values))
            for suffix, fn in [("geomean", geometric_mean), ("min", min), ("max", max)]:
                assert round(fn(values), 3) == group[metric + "_" + suffix]
    print("fastest H1 by cell", Counter(min(EXTERNAL[:3], key=lambda b: ratios[b, "B10", c][0]) for c in rows))


def board(records):
    print("board hashes", len(list(verified(BOARD, BOARD / "SHA256SUMS"))))
    for b in ("B6", "B7", "B10"):
        sim = records[b, PRIMARY]
        seen = Counter()
        with (BOARD / b / "receipts.jsonl").open() as stream:
            for line in stream:
                r = json.loads(line)
                if r["t"] != "hop":
                    continue
                u, i = r["unit"], r["hop_index"]
                assert i == seen[u] and r["words"][12] == sim[u]["cls"][i]
                if b != "B6":
                    assert r["ts"][12] - r["ts"][0] == sim[u]["l2"][i]
                seen[u] += 1
        assert seen == {u: len(r["l2"]) for u, r in sim.items()}
        print("board", b, seen.total())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    list(verified(G, G / "SHA256SUMS"))
    records, ratios, scheduled = rebuild()
    compare(ratios, scheduled)
    capacity(ratios)
    board(records)
    print("differences over 0.1%", errors)
    raise SystemExit(bool(errors))
