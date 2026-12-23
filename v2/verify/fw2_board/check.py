"""Judges the receipts of the fw2 board run (or of its rehearsal) on the PC. Nothing from the board is trusted.

  python check.py <session folder> <receipts folder> <summary.json> [receipts folder of the rehearsal, for the cycles]

Every expected word comes from reference/oracle.py: each distinct window is computed again from the raw samples. The stream of a long job repeats, so its
outputs repeat too once the stream has filled the window; the CRC-32 of every block of hops and of the whole output is computed from the expected words and
compared with the board's: the block CRCs of the host program, and the CRC-32 that the PL computes over every word the SoC writes. Around every point where
a counter of the firmware goes back the words themselves are compared.
A job ends  right  (everything equal) | wrong  (right up to a hop, every hop from there on wrong) | stop  (right up to a hop, then an error of the sequencer).
Evidence class: BOARD_MEASURED only for receipts with the overlay, the clock and the registers of the target; SIM for a rehearsal.
"""
import json
import math
import multiprocessing
import os
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle  # noqa: E402
from prepare import sha  # noqa: E402

BAD = 0x2E1
_o = {}


def window(args):
    mpath, spath, hop, h = args
    if mpath not in _o:
        _o.clear()
        _o[mpath] = Oracle(json.load(open(mpath)))
    s, end = np.fromfile(spath, np.int8), (h + 1) * hop
    r = _o[mpath].window(np.tile(s, -(-end // len(s)))[:end].astype(np.int64), end - 1)
    return [int(z) & 0xFFFFFFFF for z in r["logits"]] + [int(r["cls"])]


def expected(pool, folder, j):
    """Outputs of hops 0 .. settle + period - 1, and settle: from that hop on they repeat."""
    m = json.load(open(os.path.join(folder, f"{j['name']}.model.json")))
    k, s = [c["k"] for c in m["convs"]], [c["s"] for c in m["convs"]]
    reach = j["window"] - j["total_stride"] + k[0] + (k[1] - 1) * s[0] + (k[2] - 1) * s[0] * s[1]          # samples that one output depends on
    settle, period = (math.ceil(reach / j["hop"]), j["period_hops"]) if j["kind"] == "free" else (j["hops"], 1)
    n = min(settle + period, j["hops"])
    extra = [settle, settle + 1, settle + period - 1] if n == settle + period else []                       # the repetition itself, three hops checked
    args = [(os.path.join(folder, f"{j['name']}.model.json"), os.path.join(folder, j["stream"]), j["hop"], h) for h in [*range(n), *(h + period for h in extra)]]
    out = np.array(pool.map(window, args, chunksize=8), dtype="<u4")
    assert all((out[n + i] == out[h]).all() for i, h in enumerate(extra)), "the outputs do not repeat"
    return out[:n], settle, period


def frames(table, settle, period, hops):
    w = np.empty((len(hops), table.shape[1] + 1), dtype="<u4")
    w[:, 0] = 0xF2000000 | hops & 0xFFFFFF
    w[:, 1:] = table[np.where(hops < settle, hops, settle + (hops - settle) % period)]
    return w


def judge(folder, rec_dir, j, r, table, settle, period, rehearsed):
    """Returns the result of one job and the reasons why it does not end as expected."""
    fw, bad = j["K"] + 2, []
    for f, h in r["files"].items():
        if sha(os.path.join(rec_dir, f)) != h:
            bad.append(f"{f} is not the file the board wrote")
    raw = np.fromfile(os.path.join(rec_dir, f"{j['name']}.raw.bin"), dtype="<u4").reshape(-1, 2)
    blocks = np.fromfile(os.path.join(rec_dir, f"{j['name']}.blocks.bin"), dtype="<u4").reshape(-1, 2)
    kept = np.concatenate([np.arange(a, b, dtype=np.int64) for a, b in j["keep"]])
    n = len(raw) // fw                                                                                      # whole hops among the words that were kept
    ok = (raw[:n * fw, 1].reshape(n, fw) == frames(table, settle, period, kept[:n])).all(axis=1)
    crc, block_ok = 0, []
    for i, a in enumerate(range(0, j["hops"], j["block"])):
        w = frames(table, settle, period, np.arange(a, min(a + j["block"], j["hops"]), dtype=np.int64)).tobytes()
        crc = zlib.crc32(w, crc)
        if i < len(blocks):
            block_ok.append(zlib.crc32(w) == blocks[i, 0])
    block_ok, words = np.array(block_ok, dtype=bool), j["hops"] * fw
    out = dict(name=j["name"], hops=j["hops"], expected=j["expected"], hops_compared_word_for_word=n, hops_right=int(ok.sum()), blocks=len(blocks),
               blocks_right=int(block_ok.sum()), distinct_outputs=len(np.unique(table[-period if j["kind"] == "free" else 0:], axis=0)), samples=r["sent"] * 4,
               seconds=r["wall_s"], hw_crc="%08x" % r["hw_crc"], expected_crc="%08x" % crc)
    link = dict(boot=r["booted"], pushed=r["hw_pushed"] == r["sent"], count=r["hw_count"] == r["got"], crc=r["hw_crc"] == r["host_crc"], drained=r["out_level"] == 0)
    bad += [f"receipt: {k}" for k, v in link.items() if not v]                                              # true for every job, also for a control
    whole = r["stop"] == 0 and r["got"] == words and r["sent"] == r["hw_consumed"] == j["hops"] * j["hop"] // 4 and not r["status"] & BAD and n == len(kept) \
        and len(blocks) == j["hops"] // j["block"] and r["program_status"] == 0
    if whole and ok.all() and block_ok.all() and r["hw_crc"] == crc:
        out["ended"] = "right"
    else:
        first = int(kept[int(np.argmin(ok))]) if not ok.all() else int(kept[n]) if n < len(kept) else None  # first hop that is wrong or missing
        out["first_wrong"] = first
        if first is None:
            out["ended"] = "other"
        else:
            before, after = kept[:n] < first, blocks_after(j, first, len(blocks))
            clean = ok[before].all() and not ok[~before].any() and block_ok[:first // j["block"]].all() and not block_ok[after:].any()
            left = raw[n * fw:, 1]
            stopped = r["stop"] == 1 and r["status"] & 1 and (r["status"] >> 16 & 0xFF) == 9 and len(left) == 1 and left[0] >> 24 == 0xEE and n == int(before.sum())
            out["ended"] = "stop" if clean and stopped else "wrong" if clean and whole and r["hw_crc"] != crc else "other"
        if first != j["first_wrong"]:
            bad.append(f"first wrong hop {first}, expected {j['first_wrong']}")
    if out["ended"] != j["expected"] and not (j["expected"] == "fails" and out["ended"] in ("wrong", "stop")):
        bad.append(f"ended {out['ended']}, expected {j['expected']}")
    if j["kind"] == "sim":                                                                                  # the words of the RTL simulation of wrap32.py, also where they are wrong
        rtl = np.fromfile(os.path.join(folder, f"{j['name']}.rtl.bin"), dtype="<u4").reshape(-1, 2)
        out["same_words_as_rtl"] = bool(len(rtl) == len(raw) and (rtl[:, 1] == raw[:, 1]).all())
        if not out["same_words_as_rtl"]:
            bad.append("not the words of the RTL simulation")
    head = raw[:n * fw:fw, 0]
    step = (np.diff(head) & 0xFFFFFFFF)[np.diff(kept[:n]) == 1]
    out["cycles_per_hop"] = float(np.median(step)) if len(step) else None
    if rehearsed and os.path.exists(os.path.join(rehearsed, f"{j['name']}.raw.bin")):                       # cycles between hops, in the PL and in the RTL of the rehearsal
        a, b = (np.fromfile(os.path.join(d, f"{j['name']}.raw.bin"), dtype="<u4").reshape(-1, 2)[:, 0] for d in (rec_dir, rehearsed))
        m = min(j["keep"][0][1], len(a) // fw, len(b) // fw)
        d = [(np.diff(v[:m * fw:fw]) & 0xFFFFFFFF) for v in (a, b)]
        out["hops_with_the_cycles_of_the_rtl"] = f"{int((d[0] == d[1]).sum())} of {m - 1}"
    out["not_as_expected"] = bad
    return out


def blocks_after(j, first, n):
    return min(first // j["block"], n)


def main():
    folder, rec_dir, dst = sys.argv[1:4]
    rehearsed = sys.argv[4] if len(sys.argv) > 4 else None
    ses = json.load(open(os.path.join(folder, "session.json")))
    lines = [json.loads(x) for x in open(os.path.join(rec_dir, "receipts.jsonl"))]
    begin, end = next((x for x in lines if x["t"] == "begin"), {}), lines[-1]
    jobs = {x["name"]: x for x in lines if x["t"] == "job"}
    bad = []
    for what, ok in (("session", begin.get("session_sha256") == sha(os.path.join(folder, "session.json"))),
                     ("files on the board", begin.get("sha256") == ses["sha256"]),
                     ("files on the PC", all(sha(os.path.join(folder, f)) == h for f, h in ses["sha256"].items())),
                     ("board program", begin.get("host_sha256") == ses["sha256"]["board_host.py"]),
                     ("registers", begin.get("regs") == ses["registers"]),
                     ("one push per store", any(x["t"] == "mmio_check" and x["ok"] for x in lines)),
                     ("end of the run", end["t"] == "end" and end["ok"]), ("all jobs", list(jobs) == [j["name"] for j in ses["jobs"]]),
                     ("clock", bool(begin.get("rehearsal")) or abs((begin.get("fclk0_mhz") or 0) - ses["fclk0_mhz"]) < 0.01)):
        if not ok:
            bad.append(f"identity: {what}")
    res = []
    with multiprocessing.Pool(int(os.environ.get("JOBS", 14))) as pool:
        for j in ses["jobs"]:
            if j["name"] in jobs:
                res.append(judge(folder, rec_dir, j, jobs[j["name"]], *expected(pool, folder, j), rehearsed))
                x = res[-1]
                print("ok " if not x["not_as_expected"] else "BAD", x["name"], x["ended"], x["hops"], "hops,", x["hops_compared_word_for_word"], "word for word,", x["blocks_right"],
                      "of", x["blocks"], "blocks,", x["cycles_per_hop"], "cycles,", x.get("hops_with_the_cycles_of_the_rtl", ""), *x["not_as_expected"], flush=True)
    good = not bad and all(not x["not_as_expected"] for x in res)
    json.dump(dict(session=ses["name"], target=ses["target"], commit=ses["commit"], evidence_class="SIM (rehearsal)" if begin.get("rehearsal") else "BOARD_MEASURED",
                   verdict="PASS" if good else "FAIL", identity=bad, begin={k: v for k, v in begin.items() if k != "sha256"}, end=end, jobs=res),
              open(dst, "w", newline="\n"), indent=1)
    print("PASS" if good else "FAIL", ses["name"], len(res), "jobs", bad)
    sys.exit(not good)


if __name__ == "__main__":
    main()
