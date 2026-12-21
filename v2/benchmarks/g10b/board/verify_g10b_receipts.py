"""Verify raw ECG receipts, including complete paired or scale collections."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_g10b_bundle as maker
from make_g10b_bundle import CLASS, HOP, MODEL, host, read, require, run_g10, sha
from verify_g10_receipts import verify_segment
from g10.analyze import paired
from g10b.analyze import verdict


class RecordOracle(run_g10.Oracle):
    """Reuse already computed convolution columns within one causal ECG only."""

    def __init__(self, model):
        super().__init__(model)
        self.cache = {}

    def _layer(self, li, lo, hi, below):
        # Consecutive hops have overlapping ranges. Compute only the new suffix
        # with the original oracle, including its per-layer negative-index padding.
        import numpy as np
        old = self.cache.get(li)
        if old is None:
            result = super()._layer(li, lo, hi, below)
        else:
            start, end, columns = old
            require(start <= lo <= end + 1 and end < hi, "nonsequential oracle access")
            suffix = super()._layer(li, end + 1, hi, below)
            result = np.concatenate((columns[:, lo-start:], suffix), axis=1)
        self.cache[li] = lo, hi, result
        return result


def verify(bundle):
    receipt = bundle / "receipts.jsonl"
    job = read(bundle / "job.json")
    cfg = job["cfg"]
    require(re.fullmatch("[0-9a-f]{40}", job["source_commit"]), "invalid source commit")
    expected, _, samples, model, build = maker.describe(
        job["mode"], cfg, job["build"], job["batch"], job["batch_size"], job["source_commit"])
    require(job == expected, "job differs from registered inputs")
    hashes = {name: sha(bundle / name) for name in host.FILES}
    require(hashes == {**job["sha256"], "job.json": hashes["job.json"]} and
            (bundle / "SHA256SUMS").read_text() == host.checksums(hashes), "bundle hash mismatch")
    cand, params = maker.build_registers(build, job["rtl_params"])
    regs = dict(id=host.PL_ID, cand=cand, params=params)
    timing = job["mode"] == "paired" and cfg != "B6"
    records = []
    with receipt.open(encoding="utf8") as f:
        lines = map(json.loads, f)
        begin = next(lines)
        require(begin["t"] == "begin" and begin["evidence_class"] == CLASS and
                begin["sha256"] == hashes and begin["job"] == job and begin["regs"] == regs and
                begin["job_sha256"] == hashes["job.json"], "board identity mismatch")
        clock = begin["fclk0_mhz"]
        require(type(clock) in (int, float) and abs(clock - build["actual_mhz"]) <= .5, "clock mismatch")
        require(next(lines) == dict(t="mmio_check", ok=True, in_pushed=1, in_level=1), "MMIO failed")
        for si, segment in enumerate(job["segments"]):
            unit, _, _, nh = segment
            rows = [next(lines) for _ in range(nh)]
            end = next(lines)
            require(all(r["t"] == "hop" for r in rows) and end["t"] == "seg_end", "bad segment framing")
            rec = dict(config=cfg, hop=HOP, model=MODEL, unit=unit, l2=[], l3=[], l0=[], jobs=[])
            oracle = RecordOracle(model) if job["mode"] == "scale" else run_g10.Oracle(model)
            verify_segment(si, segment, rows, end, rec, job["K"], samples[unit], oracle)
            row = dict(unit=unit, hops=nh, status="OK", exact=True)
            if timing:
                sim = maker.sim_record(cfg, unit, job["streams_sha256"][unit])
                require(all(v > 0 for v in rec["l2"]), "invalid L2")
                diff = [i for i, v in enumerate(rec["l2"]) if v != sim["l2"][i]]
                row.update(l2=rec["l2"], differing_hops=diff, equal=nh-len(diff))
            records.append(row)
        end = next(lines)
        require(end["t"] == "end" and end["ok"] is True and next(lines, None) is None, "bad run end")
    out = dict(evidence_class=CLASS, verdict="PASS", job=job, receipts_sha256=sha(receipt),
               job_sha256=hashes["job.json"], fclk0_mhz=clock, records=records,
               record_count=len(records), hops=sum(r["hops"] for r in records),
               class_mismatches=0, logit_mismatches=0)
    if timing:
        equal = sum(r["equal"] for r in records)
        out["sim_l2"] = dict(equal=equal, differing=out["hops"] - equal)
    if job["mode"] == "scale":
        out["distinct_windows"] = sum(max(0, r["hops"] - model["arch"]["window"] // HOP + 1)
                                      for r in records)
    return out


def summarize(mode, bundles):
    results = [verify(p) for p in bundles]
    jobs = [r["job"] for r in results]
    first = jobs[0]
    require(all(j["mode"] == mode and j["build"] == first["build"] and
                j["source_commit"] == first["source_commit"] and
                j["batch_size"] == first["batch_size"] for j in jobs), "incompatible runs")
    units = maker.roster(mode)[1]["units"]
    out = dict(evidence_class=CLASS, runs=results)
    if mode == "paired":
        require([j["cfg"] for j in jobs] == ["B7", "B10"], "expected B7 then B10")
        require(abs(results[0]["fclk0_mhz"] - results[1]["fclk0_mhz"]) <= .5, "different clocks")
        runs = {(r["job"]["cfg"], MODEL, HOP, row["unit"]): row
                for r in results for row in r["records"]}
        stats = paired(runs, "B7", "B10", MODEL, HOP, units)
        require(stats["n_ok"] == len(units), "incomplete pair")
        out.update(pair=stats, decision=verdict(stats))
    else:
        seen = [row["unit"] for r in results for row in r["records"]]
        require(sorted(seen, key=int) == units, "missing or duplicate ECG records")
        out.update(verdict="PASS", record_count=len(seen), hops=sum(r["hops"] for r in results),
                   distinct_windows=sum(r["distinct_windows"] for r in results),
                   class_mismatches=0, logit_mismatches=0)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "pair", "merge"))
    parser.add_argument("out", type=Path)
    parser.add_argument("bundles", nargs="+", type=Path)
    args = parser.parse_args()
    if args.action == "verify":
        require(len(args.bundles) == 1, "verify takes one bundle")
        result = verify(args.bundles[0])
    else:
        result = summarize("paired" if args.action == "pair" else "scale", args.bundles)
    with args.out.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k not in ("records", "runs", "job")}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError, StopIteration) as exc:
        sys.exit("FAIL: " + (str(exc) or "truncated receipt"))
