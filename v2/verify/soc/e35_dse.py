"""G7 (E35): design-space exploration of the Fault-V 2.0 SoC. Registered configurations first, then runs.

  python e35_dse.py register      -> evidence/g7/dse_registry.json (written before any run; not edited afterwards)
  python e35_dse.py run [Cxx ...] -> sims + synth for each config (skips finished ones), raw rows in work_dse/
  python e35_dse.py table         -> evidence/g7/dse_raw.csv (every config, failures included) + dse_pareto.csv

Per config:
  sim  : run_soc.py on (a) speech flat primary, real tune stream, hop 256, 12 hops and (b) fault9 GAP, real stream,
         hop 128, 12 hops; verdict = every hop bit-exact vs the full-recompute oracle; steady cycles/hop (median).
  synth: fpga/g7_soc_ooc/synth_soc.tcl, xc7z020clg400-1, 10 ns, OOC place+route (LUT, FF, BRAM, DSP, WNS);
         fmax = 1000 / (10 - WNS) MHz; configs that only change firmware share their hardware's synthesis (noted).
  derived: latency per hop = cycles/hop / fmax (us), for each workload.
Pareto (minimise LUT and speech latency) over the valid rows (sim PASS on both workloads + routed synthesis).
"""
import csv
import json
import os
import re
import subprocess
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
PY = sys.executable
SYN = os.path.join(V2, "fpga", "g7_soc_ooc")
EV = os.path.join(V2, "evidence", "g7")
WORK = os.path.join(HERE, "work_dse")
VIV = r"D:\Xilinx\Vivado\2022.2\bin\vivado.bat"
SP = ("../../models/speech_pilot/kws10_c/model_flat_s1.json", 256, r"E:\Codex\Fault_V2_Diamond\data\derived\speech_tune_stream.npy")
F9 = ("../../models/cwru_pilot/fault9_v1/model_gap_s2.json", 128, "../../fpga/fw_v1/build/stream_gap.npy")

# id: (description, rtl params, core, P, fw flags (speech / fault9), fw-bytes, synth tag (shared hardware) or None)
CONFIGS = {
    "C01": ("baseline: P=1, QD=8, W=16, no cert, zmmul_p core, default firmware", {}, "v1_zmmul_p", 1, ("", ""), 2048, "C01"),
    "C02": ("FAST_GAP firmware (rolling frame sum + RQNT8 instruction for the GAP FC1)", {}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C01"),
    "C03": ("engine write queue QD=4", {"SEQ_QD": 4}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C03"),
    "C04": ("engine write queue QD=16", {"SEQ_QD": 16}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C04"),
    "C05": ("index width W=10 (speech ring 0 C=280 needs W>=11: expected compile rejection)", {"SEQ_W": 10}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C05"),
    "C06": ("index width W=12", {"SEQ_W": 12}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C06"),
    "C07": ("certified-head hardware present (pair scheme), firmware ALWAYS_FULL (ADR-0021)", {"SEQ_CERT": 1}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C07"),
    "C08": ("certified-head hardware present (class scheme), firmware ALWAYS_FULL", {"SEQ_CERT": 1, "SEQ_CSCHEME": 1}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C08"),
    "C09": ("host core v1_zmmul (Zmmul, not pipelined custom unit)", {}, "v1_zmmul", 1, ("", "-DFAST_GAP"), 2048, "C09"),
    "C10": ("engine P=4 (4 lanes) on the single-A-port memory region", {"SEQ_P": 4}, "v1_zmmul_p", 4, ("", "-DFAST_GAP"), 2048, "C10"),
    "C11": ("firmware region 1 KiB (--fw-bytes=1024, more model capacity)", {}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 1024, "C01"),
    "C12": ("1.0 reference SoC (final/design/rtl), B1 firmware; cycles from evidence/g4 (276,487 / fault9 hop)", None, None, None, None, None, "C12"),
    "C13": ("data memory response delay 2 cycles (DMEM_DELAY=2)", {"DMEM_DELAY": 2}, "v1_zmmul_p", 1, ("", "-DFAST_GAP"), 2048, "C13"),
}


def register():
    os.makedirs(EV, exist_ok=True)
    p = os.path.join(EV, "dse_registry.json")
    if os.path.exists(p):
        raise SystemExit("registry exists; it is not rewritten")
    json.dump(dict(registered_utc=datetime.datetime.utcnow().isoformat() + "Z", protocol=__doc__,
                   configs={k: dict(desc=v[0], rtl_params=v[1], core=v[2], P=v[3], fw_flags=v[4], fw_bytes=v[5],
                                    synth=v[6]) for k, v in CONFIGS.items()}), open(p, "w"), indent=1)
    print("registered", len(CONFIGS))


def sim(cid, wl, model, hop, stream, P, params, core, flags, fwb):
    name = f"dse_{cid}_{wl}"
    args = [PY, os.path.join(HERE, "run_soc.py"), name, model, str(hop), stream, "12", f"--P={P}", f"--core={core}",
            f"--fw-bytes={fwb}"]
    if params:
        args.append("--rtl-params=" + ",".join(f"{k}:{v}" for k, v in params.items()))
    if flags:
        args.append(f"--fw-flags={flags}")
    r = subprocess.run(args, cwd=HERE, capture_output=True, text=True)
    res = os.path.join(HERE, f"work_{name}", "result.json")
    if r.returncode or not os.path.exists(res):
        return dict(verdict="FAIL", note=(r.stdout + r.stderr).strip()[-300:])
    j = json.load(open(res))
    return dict(verdict=j["verdict"], cycles_per_hop=j["steady_cycles_per_hop"], hops_ok=j["hops_ok"],
                note="; ".join(j["errors"][:1] + j["seq_errors"][:1] + j["halt"][:1]))


def synth(tag, params, core):
    rpt = os.path.join(SYN, f"util_{tag}.rpt")
    if not os.path.exists(rpt):
        gens = [f"{k}:{v}" for k, v in (params or {}).items()]   # vivado.bat splits K=V; synth_soc.tcl maps K:V
        subprocess.run([VIV, "-mode", "batch", "-nojournal", "-log", f"vivado_{tag}.log", "-source", "synth_soc.tcl",
                        "-tclargs", tag, core] + gens, cwd=SYN, capture_output=True, text=True)
    return synth_numbers(tag)


def synth_numbers(tag):
    rpt, tim = os.path.join(SYN, f"util_{tag}.rpt"), os.path.join(SYN, f"timing_{tag}.rpt")
    if not (os.path.exists(rpt) and os.path.exists(tim)):
        return dict(status="FAIL")
    u = open(rpt).read()
    g = lambda k: float(re.search(r"^\| " + re.escape(k) + r"\s*\|\s*([\d.]+)", u, re.M).group(1))
    t = open(tim).read()
    m = re.search(r"WNS\(ns\).*?\n.*?\n\s*(-?[\d.]+)", t)
    wns = float(m.group(1))
    return dict(status="ROUTED", lut=int(g("Slice LUTs")), ff=int(g("Slice Registers")), bram=g("Block RAM Tile"),
                dsp=int(g("DSPs")), wns=wns, fmax_mhz=round(1000.0 / (10.0 - wns), 2))


def run(ids):
    os.makedirs(WORK, exist_ok=True)
    for cid in ids:
        out = os.path.join(WORK, f"{cid}.json")
        if os.path.exists(out):
            continue
        desc, params, core, P, flags, fwb, stag = CONFIGS[cid]
        row = dict(id=cid, desc=desc)
        if cid == "C12":
            row["synth"] = synth("C12", {}, "v1:../../final/design/rtl")
            row["sim_sp"] = dict(verdict="NOT_RUN", note="1.0 firmware has no speech flat port")
            row["sim_f9"] = dict(verdict="REFERENCE", cycles_per_hop=276487, note="1.0 B1 measured in evidence/g4")
        else:
            row["sim_sp"] = sim(cid, "sp", SP[0], SP[1], SP[2], P, params, core, flags[0], fwb)
            row["sim_f9"] = sim(cid, "f9", F9[0], F9[1], F9[2], P, params, core, flags[1], fwb)
            row["synth"] = synth(stag, params, core) if stag == cid else dict(synth_numbers(stag), shared_with=stag)
        json.dump(row, open(out, "w"), indent=1)
        print(cid, row["sim_sp"]["verdict"], row["sim_f9"]["verdict"], row["synth"].get("status"), flush=True)


def table():
    rows = []
    for cid in CONFIGS:
        p = os.path.join(WORK, f"{cid}.json")
        if not os.path.exists(p):
            rows.append(dict(id=cid, desc=CONFIGS[cid][0], status="NOT_RUN"))
            continue
        r = json.load(open(p))
        s, a, b = r["synth"], r["sim_sp"], r["sim_f9"]
        f = s.get("fmax_mhz")
        lat = lambda c: round(c / f, 1) if (c and f) else None
        rows.append(dict(id=cid, desc=r["desc"], sim_sp=a["verdict"], sp_cycles_per_hop=a.get("cycles_per_hop"),
                         sim_f9=b["verdict"], f9_cycles_per_hop=b.get("cycles_per_hop"), synth=s.get("status"),
                         synth_shared_with=s.get("shared_with", ""), lut=s.get("lut"), ff=s.get("ff"), bram=s.get("bram"),
                         dsp=s.get("dsp"), wns_ns=s.get("wns"), fmax_mhz=f, sp_latency_us=lat(a.get("cycles_per_hop")),
                         f9_latency_us=lat(b.get("cycles_per_hop")),
                         note=" | ".join(x for x in (a.get("note", ""), b.get("note", "")) if x)[:200]))
    for r in rows:
        r["valid"] = r.get("sim_sp") == "PASS" and r.get("sim_f9") == "PASS" and r.get("synth") == "ROUTED"
    keys = list(rows[0].keys()) if "lut" in rows[0] else sorted({k for r in rows for k in r})
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("id", "desc", "valid"), k))
    with open(os.path.join(EV, "dse_raw.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader()
        w.writerows(rows)
    val = [r for r in rows if r["valid"]]
    par = [r for r in val if not any((o["lut"] <= r["lut"] and o["sp_latency_us"] <= r["sp_latency_us"]) and
                                     (o["lut"] < r["lut"] or o["sp_latency_us"] < r["sp_latency_us"]) for o in val)]
    with open(os.path.join(EV, "dse_pareto.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, keys)
        w.writeheader()
        w.writerows(sorted(par, key=lambda r: r["lut"]))
    print(f"registered {len(rows)}, run {sum(r.get('status') != 'NOT_RUN' for r in rows)}, valid {len(val)}, "
          f"pareto {[r['id'] for r in par]}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "register":
        register()
    elif cmd == "run":
        run(sys.argv[2:] or list(CONFIGS))
    else:
        table()
