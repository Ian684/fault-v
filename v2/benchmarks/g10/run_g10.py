"""G10 runner (ADR-0024/0025): one configuration on one stream on the 2.0 SoC RTL (SIM), with boundary stamps.

  python run_g10.py <config> <model.json> <hop> <stream.npy> <n_hops> <out.json> [--unit=ID] [--keep]

Builds the model image (tools/fv2c.py), the firmware variant of <config>, the boot images and the sensor stream of that
configuration, runs xsim of verify/soc/tb_soc.sv on the G8 K4 RTL (CPU_REQ_REG=1, CPU_REQ_DEC=1) and checks every
hop's K logits and class against reference/oracle.py (full recomputation). Writes the run record of analyze.py:
l2 = class word - 0xF3 stamp, l3 = hop-to-hop header interval, l0 = engine busy cycles, jobs = sequencer jobs, all
per hop. Evidence class: SIM.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
SOC = os.path.join(V2, "verify", "soc")
sys.path.insert(0, SOC)
sys.path.insert(0, os.path.join(V2, "reference"))
import run_soc  # noqa: E402
from oracle import Oracle  # noqa: E402

K4 = {"CPU_REQ_REG": 1, "CPU_REQ_DEC": 1}


def b6_chunks(model):
    """Chunks of S samples B6 feeds per hop: the T head frames plus m frames so the first head frame's receptive field
    lies inside the fed samples (then the zero history after EPOCH never reaches a frame the head uses)."""
    convs = model["convs"]
    R, cum = convs[0]["k"], convs[0]["s"]
    for c in convs[1:]:
        R += (c["k"] - 1) * cum
        cum *= c["s"]
    S, T = cum, model["arch"]["window"] // cum
    m = max(0, -(-(R - S) // S))
    return S, T, m, T + m


def config(cfg, model):
    """(fw flags, rtl params, sensor stream builder). Every configuration gets -DSTAMP."""
    if cfg == "B10":
        return "-DSTAMP" + (" -DFAST_GAP" if model["fc1"].get("input") == "frame_sum" else ""), dict(K4), None
    if cfg == "B6":
        S, T, m, nch = b6_chunks(model)
        return f"-DSTAMP -DB6_DENSE -DB6_NCH={nch}", dict(K4), ("b6", S, nch)
    cert = dict(K4, SEQ_CERT=1, SEQ_CSCHEME=1)                      # G7 DSE C08 hardware (class intervals)
    if cfg == "B8":
        S, T, m, nch = b6_chunks(model)
        return f"-DSTAMP -DCERT_HEAD -DB6_DENSE -DB6_NCH={nch}", cert, ("b6", S, nch)
    if cfg == "B9":
        return "-DSTAMP -DCERT_HEAD", cert, None
    if cfg == "B7":
        return "-DSTAMP -DB7_SWSTATE", dict(K4), None
    raise SystemExit(f"config {cfg} not built yet")


def sensor_words(x, hop, nh, mode, ep=None):
    if mode is None:
        s = x[: nh * hop]
    else:
        _, S, nch = mode
        parts = []
        for h in range(nh):
            end = (h + 1) * hop                                   # samples 0..end-1 exist after hop h
            since = end - ep * hop if ep is not None and h >= ep else end   # gate: only samples since the restart
            n = min(nch, since // S)
            parts.append(x[end - n * S: end])
        s = np.concatenate(parts)
    s = s.astype(np.int64)
    return [int((s[i] & 0xFF) | (s[i + 1] & 0xFF) << 8 | (s[i + 2] & 0xFF) << 16 | (s[i + 3] & 0xFF) << 24)
            for i in range(0, len(s), 4)]


def main():
    cfg, mpath, hop, spath, nh, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), sys.argv[6]
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[7:] if "=" in a}
    model = json.load(open(mpath))
    flags, params, mode = config(cfg, model)
    ep = int(opt["epoch-at"]) if "epoch-at" in opt else None        # gate: stream restart (EPOCH) at hop ep
    if ep is not None and not opt.get("negctl-no-fw-epoch"):     # negative control: oracle restarts, firmware does not
        flags += f" -DEPOCH_AT={ep}"
    name = f"g10_{cfg}_{os.path.splitext(os.path.basename(mpath))[0]}_{hop}_{opt.get('unit', 'u')}"
    rp = ",".join(f"{k}:{v}" for k, v in params.items())
    r = subprocess.run([sys.executable, os.path.join(SOC, "run_soc.py"), name, mpath, str(hop), spath, str(nh),
                        f"--fw-flags={flags}", f"--rtl-params={rp}", "--prepare-only=1"]
                       + ([f"--tool={os.path.join(V2, 'tools', 'fv2c_b7.py')}"] if cfg == "B7" else [])
                       + ([f"--tool={os.path.join(HERE, 'fv2c_cert1.py')}"] if cfg in ("B8", "B9") else []),
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("prepare: " + r.stdout + r.stderr)
    work = os.path.join(SOC, f"work_{name}")
    x = np.load(spath).astype(np.int64)
    words = sensor_words(x, hop, nh, mode, None if opt.get("negctl-no-fw-epoch") else ep)
    open(os.path.join(work, "stream.hex"), "w").write("\n".join(f"{w:08x}" for w in words) + "\n")
    man = json.load(open(os.path.join(work, "compiled", "manifest.json")))
    K = man["K"]
    maxc = int(opt.get("max-cycles", nh * 3_000_000 + 200_000))
    args = open(os.path.join(work, "soc_args.txt")).read().split()
    cert = cfg in ("B8", "B9")
    fw = K + 6 + cert                                                # words per stamped hop (+ status 0x03 for B8/B9)
    args[5], args[7], args[8] = str(len(words)), str(fw - 2), str(maxc)   # tb counts a hop every kk+2 words
    open(os.path.join(work, "soc_args.txt"), "w").write(" ".join(args) + "\n")
    shutil.rmtree(os.path.join(work, "xsim.dir"), ignore_errors=True)
    run_soc.top_wrapper(work, params)
    for tool, a in (("xvlog.bat", ["--sv"] + run_soc.rtl_files() + ["tb_top.sv"]),
                    ("xelab.bat", ["tb_top", "-s", "tb_top", "--debug", "off"])):
        r = subprocess.run([os.path.join(run_soc.VIV, tool)] + a, cwd=work, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(tool + ": " + r.stdout[-3000:])
    log = os.path.join(work, "soc.log")
    subprocess.run([os.path.join(run_soc.VIV, "xsim.bat"), "tb_top", "-runall", "-log", log], cwd=work,
                   capture_output=True)
    txt = open(log).read()
    outs = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", txt, re.M)]
    macs_at = {int(c): int(v) for c, v in re.findall(r"^MACS (\d+) (\d+)", txt, re.M)}   # cumulative, at each F4 stamp
    oracle = Oracle(model)
    hops, i, errors = [], 0, re.findall(r"^(?:ERROR|SEQERR|HALT).*", txt, re.M)
    while i < len(outs):
        c, w = outs[i]
        if w >> 24 != 0xF3:
            errors.append(f"expected stamp at word {i}: {w:08x}"); break
        if i + fw > len(outs):
            break
        hc, hw = outs[i + 1]
        h = hw & 0xFFFFFF
        logits = [v - (1 << 32) if v >> 31 else v for _, v in outs[i + 2:i + 2 + K]]
        cc, cls = outs[i + 2 + K]
        st3 = outs[i + 3 + K][1] if cert else None
        tail = outs[i + 3 + K + cert:i + fw]
        if hw >> 24 != 0xF2 or tail[0][1] >> 24 != 0xF4:
            errors.append(f"bad frame at word {i}"); break
        if ep is not None and h >= ep:                              # the stream restarted at hop ep
            xs, t_end = x[ep * hop:], (h - ep) * hop + hop - 1
        else:
            xs, t_end = x, h * hop + hop - 1
        ref = oracle.window(xs[:t_end + 1], t_end)
        certified = bool(cert and not (st3 >> 6) & 1)
        if certified:                                               # class-only: no logits, class must be exact
            ok = cls == ref["cls"] and all(w == 0x80000000 for _, w in outs[i + 2:i + 2 + K]) and (st3 >> 2) & 1 == 1
        else:
            ok = logits == [int(z) for z in ref["logits"]] and cls == ref["cls"]
        hops.append(dict(hop=h, stamp=c, header=hc, cls_cycle=cc, ok=ok, cls=cls, ref_cls=int(ref["cls"]),
                         busy=tail[1][1], jobs=tail[2][1], macs=macs_at.get(tail[0][0]), certified=certified,
                         steps=(st3 >> 16) & 0xFF if cert else None))
        i += fw
    l2 = [hh["cls_cycle"] - hh["stamp"] for hh in hops]
    l3 = [b["header"] - a["header"] for a, b in zip(hops, hops[1:])]
    l3 = [None] + l3
    l0 = [b["busy"] - a["busy"] for a, b in zip([dict(busy=0, jobs=0)] + hops, hops)]
    jobs = [b["jobs"] - a["jobs"] for a, b in zip([dict(busy=0, jobs=0)] + hops, hops)]
    macs = ([b["macs"] - a["macs"] for a, b in zip([dict(macs=0)] + hops, hops)]
            if hops and all(hh["macs"] is not None for hh in hops) else None)
    exact = len(hops) == nh and all(hh["ok"] for hh in hops)
    status = "TIMEOUT" if "TIMEOUT" in txt else ("ERROR" if errors else ("OK" if exact else "MISMATCH"))
    rec = dict(config=cfg, model=os.path.relpath(mpath, V2).replace("\\", "/"), hop=hop, unit=opt.get("unit", "u"),
               status=status, exact=exact, epoch_at=ep, hops_checked=len(hops), hops_ok=sum(hh["ok"] for hh in hops),
               l2=l2, l3=l3, l0=l0, jobs=jobs, macs=macs, cls=[hh["cls"] for hh in hops],
               certified=[hh["certified"] for hh in hops] if cert else None,
               cert_steps=[hh["steps"] for hh in hops] if cert else None, fw_flags=flags, rtl_params=params,
               sensor_words=len(words), budget=man["budget"], errors=errors, evidence_class="SIM", work=work)
    json.dump(rec, open(out, "w"), indent=1)
    print(json.dumps({k: rec[k] for k in ("config", "status", "hops_checked", "hops_ok")} |
                     {"l2_med": float(np.median(l2[3:])) if len(l2) > 3 else None,
                      "l0_med": float(np.median(l0[3:])) if len(l0) > 3 else None}))
    if not opt.get("keep"):
        shutil.rmtree(os.path.join(work, "xsim.dir"), ignore_errors=True)


if __name__ == "__main__":
    main()
