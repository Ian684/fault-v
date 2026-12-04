"""G4 (E23): real-feed vs saturated utilization of fv2_dot_engine2 from the RTL sim logs (SIM).

For each job set (one hop of the streaming schedule of a frozen model) and P: engine cycles (accept -> done), issue
cycles, bias-table cycles, write-queue stall cycles, writes, MACs (= sum of M * G * 4), MAC/cycle and utilization
against the saturated peak 4P MAC/cycle. Also the per-layer breakdown and the analytic model's prediction.
  python g4_util_summary.py <feed2_dir> <out.json>
"""
import json
import os
import re
import sys


def parse(log):
    rows = []
    for m in re.finditer(r"^JOB (\d+) cycles=(\d+) busy=(\d+) issue=(\d+) bias=(\d+) stall=(\d+) writes=(\d+) G=(\d+) M=(\d+) rq=(\d+) bad=(\d+) reads=(\d+)",
                         open(log).read(), re.M):
        j, cyc, busy, iss, bias, stall, wr, G, M, rq, bad, rd = map(int, m.groups())
        rows.append(dict(job=j, cycles=cyc, issue=iss, bias=bias, stall=stall, writes=wr, G=G, M=M, rq=rq, bad=bad, reads=rd))
    return rows


def main():
    d, out = sys.argv[1], sys.argv[2]
    res = {}
    for s, name in (("sp", "speech_flat_s1 (primary)"), ("f9", "fault9_v1_gap_s2")):
        for P in (1, 4):
            rows = parse(os.path.join(d, f"engine2_{s}_p{P}.log"))
            assert rows and all(r["bad"] == 0 for r in rows)
            macs = sum(r["M"] * r["G"] * 4 for r in rows)
            cyc = sum(r["cycles"] for r in rows)
            agg = dict(jobs=len(rows), cycles=cyc, issue=sum(r["issue"] for r in rows), bias=sum(r["bias"] for r in rows),
                       stall=sum(r["stall"] for r in rows), writes=sum(r["writes"] for r in rows), reads=sum(r["reads"] for r in rows), macs=macs,
                       mac_per_cycle=round(macs / cyc, 3), peak=4 * P, utilization=round(macs / cyc / (4 * P), 3),
                       issue_utilization=round(macs / max(1, sum(r["issue"] for r in rows)) / (4 * P), 3))
            # per (G, M) shape = per layer
            shapes = {}
            for r in rows:
                k = f"G={r['G']},M={r['M']},rq={r['rq']}"
                e = shapes.setdefault(k, dict(jobs=0, cycles=0, macs=0))
                e["jobs"] += 1; e["cycles"] += r["cycles"]; e["macs"] += r["M"] * r["G"] * 4
            for e in shapes.values():
                e["utilization"] = round(e["macs"] / e["cycles"] / (4 * P), 3)
            agg["per_shape"] = shapes
            res[f"{name} P={P}"] = agg
            print(f"{name:26s} P={P}: jobs={agg['jobs']} cycles={cyc} MAC={macs} MAC/cyc={agg['mac_per_cycle']} "
                  f"util={agg['utilization']} (issue-only {agg['issue_utilization']}) bias={agg['bias']} stall={agg['stall']} writes={agg['writes']} reads={agg['reads']} "
                  f"bytes/MAC={4 * (agg['reads'] + agg['writes']) / macs:.3f}")
            agg['bytes_per_mac'] = round(4 * (agg['reads'] + agg['writes']) / macs, 3)
            for k, e in shapes.items():
                print(f"    {k:22s} jobs={e['jobs']:3d} cycles={e['cycles']:6d} util={e['utilization']}")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
