"""G8 (E38/E40): check board receipts on the PC with the independent oracle. Nothing from the board is trusted:
every window's K logits and class are recomputed by reference/oracle.py (full recomputation from the raw input
stream) and compared word for word; the board's hardware CRC-32 / count / consumed receipts are compared with the
words the host drained; identities (bit/hwh/images/stream sha256) are compared with the bundle manifest.

  python verify_receipts.py <bundle_dir> <receipts.jsonl> <summary.json>

Evidence class: BOARD_MEASURED only if the receipts came from the physical board (the host program records the
board hostname and the PL ID register; a simulation cannot produce them through this path).
"""
import json
import os
import statistics
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle  # noqa: E402


def s32(v):
    return v - (1 << 32) if v >> 31 else v


def main():
    bdir, rpath, spath = sys.argv[1:4]
    man = json.load(open(os.path.join(bdir, "manifest.json")))
    job = json.load(open(os.path.join(bdir, "job.json")))
    model = json.load(open(os.path.join(V2, man["model"])))
    x = np.frombuffer(open(os.path.join(bdir, job["stream"]), "rb").read(), dtype=np.int8).astype(np.int64)
    hop, K = job["hop"], job["K"]
    oracle = Oracle(model)
    lines = [json.loads(l) for l in open(rpath) if l.strip()]
    begin = [l for l in lines if l["t"] == "begin"]
    res = dict(bundle=man["tag"], receipts=os.path.basename(rpath), errors=[], windows=0, windows_ok=0,
               class_mismatch=0, logit_mismatch=0, segments=0, segments_ok=0, replays=0)
    if not begin:
        res["errors"].append("no begin record")
    for b in begin:
        for k, h in b["sha256"].items():
            if man["sha256"].get(k) != h:
                res["errors"].append(f"identity mismatch {k}")
        if b["regs"]["id"] != 0xF2B00100:
            res["errors"].append("PL ID register wrong")
        res["host"] = b["host"]; res["regs"] = b["regs"]; res["time"] = b["time"]
        res["fclk0_mhz"] = b.get("fclk0_mhz")
        want = man.get("build_result", {}).get("actual_mhz")
        if isinstance(res["fclk0_mhz"], (int, float)) and isinstance(want, (int, float)) and abs(res["fclk0_mhz"] - want) > 0.5:
            res["errors"].append(f"PL clock {res['fclk0_mhz']} MHz differs from the build's {want} MHz")
        if b["regs"].get("cand") != man.get("build_result", {}).get("cand_id", b["regs"].get("cand")):
            res["errors"].append("candidate ID register differs from the bundle")
    hops_by_seg, cyc = {}, []
    for l in lines:
        if l["t"] == "hop":
            hops_by_seg.setdefault((l["rep"], l["seg"]), []).append(l)
    seen = set()
    for l in [l for l in lines if l["t"] == "seg_end"]:
        key = (l["rep"], l["seg"])
        res["segments"] += 1
        hs = hops_by_seg.get(key, [])
        s0, n = l["start_hop"], l["hops"]
        xs = x[s0 * hop:]
        ok = l["error"] is None and l["boot_ok"] and len(hs) == n and not l["partial"]
        crc = 0
        for i, h in enumerate(hs):
            w = [int(v, 16) for v in h["words"]]
            for v in w:
                crc = zlib.crc32(v.to_bytes(4, "little"), crc)
            hid = w[0] & 0xFFFFFF
            if w[0] >> 24 != 0xF2 or hid != i:
                res["errors"].append(f"rep{key[0]} seg{key[1]}: bad header {w[0]:08x} at {i}")
                ok = False
                continue
            t_end = hid * hop + hop - 1
            ref = oracle.window(xs[:t_end + 1], t_end)
            lg = [s32(v) for v in w[1:1 + K]]
            res["windows"] += 1
            if (s0 + hid) in seen:
                res["replays"] += 1
            seen.add(s0 + hid)
            good = True
            if lg != [int(z) for z in ref["logits"]]:
                res["logit_mismatch"] += 1; good = False
            if w[1 + K] != int(ref["cls"]):
                res["class_mismatch"] += 1; good = False
            res["windows_ok"] += good
            ok &= good
            if i:
                cyc.append((h["stamp"] - hs[i - 1]["stamp"]) & 0xFFFFFFFF)
        rc = dict(host_crc=l["host_crc"] == "%08x" % crc, hw_crc=l["hw_crc"] == l["host_crc"],
                  hw_count=l["hw_count"] == l["drained_words"] == n * (K + 2),
                  consumed=l["hw_consumed"] == l["sent_words"] == n * hop // 4,
                  sticky=int(l["status"], 16) & 0xE0 == 0)
        for k, v in rc.items():
            if not v:
                res["errors"].append(f"rep{key[0]} seg{key[1]}: receipt {k} failed")
                ok = False
        if l["error"]:
            res["errors"].append(f"rep{key[0]} seg{key[1]}: {l['error']}")
        res["segments_ok"] += ok
    end = [l for l in lines if l["t"] == "end"]
    res["end"] = end[-1] if end else None
    if not end:
        res["errors"].append("no end record (run interrupted)")
    res["distinct_windows"] = len(seen)
    res["cycles_per_hop_median"] = statistics.median(cyc) if cyc else None
    res["verdict"] = "PASS" if (not res["errors"] and res["windows"] and res["windows"] == res["windows_ok"]
                                and res["segments"] == res["segments_ok"]) else "FAIL"
    json.dump(res, open(spath, "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("bundle", "verdict", "windows", "distinct_windows", "replays",
                                          "class_mismatch", "logit_mismatch", "segments", "segments_ok",
                                          "cycles_per_hop_median")}), res["errors"][:5])


if __name__ == "__main__":
    main()
