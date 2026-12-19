"""H2T board bundle (target fv2-pynq-h2t-k4_62): the G8 bundle format of v2/verify/board/make_bundle.py (pinned, not
changed), with the bitstream taken from fpga/h2t_board/out/<build_tag>/ and the record written to
v2/evidence/h2t_board/bundles/<tag>.json (evidence/g8 is append-only G8 evidence).

  python make_bundle_h2t.py <tag> <build_tag> <model.json> <hop> <stream.npy> <segments> [run_soc options...]

Images come from verify/soc/run_soc.py --prepare-only, as for G8. The board side is the unchanged fv2_host.py.
Bundle directory: ../data/derived/board/bundles/<tag>/ (outside the repo).
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "verify", "board"))
sys.path.insert(0, os.path.join(V2, "fpga", "g8_board"))
from make_bundle import OUT, sha  # noqa: E402
from collect import tcl_list  # noqa: E402


def build_result(bo):
    raw = tcl_list(open(os.path.join(bo, "build.tcl.dict"), encoding="utf-8").read())
    d = dict(zip(raw[::2], raw[1::2]))
    gens = tcl_list(d["generics"])
    return dict(tag=d["tag"], pass_=d["pass"] == "1", timing_ok=d["timing_ok"] == "1", wns=float(d["wns"]),
                whs=float(d["whs"]), actual_mhz=float(d["actual_mhz"]), generics=gens,
                drc_errors=int(d["drc_errors"]), build_dict_sha256=sha(os.path.join(bo, "build.tcl.dict")))


def main():
    tag, btag, mpath, hop, spath, segs = sys.argv[1:7]
    extra = sys.argv[7:]
    hop = int(hop)
    nseg_h, nseg = map(int, segs.split("x"))
    total = nseg_h * nseg
    bo = os.path.join(V2, "fpga", "h2t_board", "out", btag)
    build = build_result(bo)
    if not (build["pass_"] and build["timing_ok"] and build["drc_errors"] == 0):
        raise SystemExit(f"build {btag} did not pass its checks; refusing to bundle it")
    gen = dict(g.split(":") for g in build["generics"])
    rtlp = dict(kv.split(":") for a in extra if a.startswith("--rtl-params=") for kv in a.split("=", 1)[1].split(","))
    for k in set(gen) - {"CAND_ID"}:
        if rtlp.get(k) != gen[k]:
            raise SystemExit(f"bundle images built with {k}={rtlp.get(k)} but bitstream has {k}={gen[k]}")
    soc = os.path.join(V2, "verify", "soc")
    r = subprocess.run([sys.executable, os.path.join(soc, "run_soc.py"), f"bundle_{tag}", os.path.abspath(mpath),
                        str(hop), os.path.abspath(spath), str(total), "--prepare-only=1"] + extra,
                       cwd=soc, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    info = json.loads(r.stdout.strip().splitlines()[-1])
    work = info["work"]
    b = os.path.join(OUT, tag)
    if os.path.exists(b):
        raise SystemExit(f"bundle {b} exists; use a new tag")
    os.makedirs(b)
    shutil.copy(os.path.join(bo, f"{btag}.bit"), os.path.join(b, "fv2.bit"))
    shutil.copy(os.path.join(bo, f"{btag}.hwh"), os.path.join(b, "fv2.hwh"))
    for f in ("imem.hex", "dmem.hex"):
        shutil.copy(os.path.join(work, f), os.path.join(b, f))
    shutil.copy(os.path.join(work, "compiled", "scratch.hex"), os.path.join(b, "scratch.hex"))
    x = np.load(spath).astype(np.int8)[: total * hop]
    assert len(x) == total * hop, "stream too short"
    open(os.path.join(b, "stream.bin"), "wb").write(x.tobytes())
    shutil.copy(os.path.join(V2, "verify", "board", "fv2_host.py"), os.path.join(b, "fv2_host.py"))
    job = dict(bit="fv2.bit", hwh="fv2.hwh", imem="imem.hex", dmem="dmem.hex", scratch="scratch.hex",
               stream="stream.bin", hop=hop, K=info["K"], segments=[[i * nseg_h, nseg_h] for i in range(nseg)])
    json.dump(job, open(os.path.join(b, "job.json"), "w"), indent=1)
    files = ("fv2.bit", "fv2.hwh", "imem.hex", "dmem.hex", "scratch.hex", "stream.bin", "job.json", "fv2_host.py")
    man = dict(tag=tag, target="fv2-pynq-h2t-k4_62", build=btag, build_result=build,
               model=os.path.relpath(os.path.abspath(mpath), V2).replace("\\", "/"), model_sha256=sha(mpath),
               stream_source=os.path.abspath(spath), run_soc_options=extra, hop=hop, K=info["K"], hops=total,
               segments=job["segments"], budget=info["budget"],
               sha256={k: sha(os.path.join(b, f)) for k, f in
                       zip(("bit", "hwh", "imem", "dmem", "scratch", "stream", "job", "host"), files)})
    json.dump(man, open(os.path.join(b, "manifest.json"), "w"), indent=1)
    ev = os.path.join(V2, "evidence", "h2t_board", "bundles")
    os.makedirs(ev, exist_ok=True)
    json.dump(man, open(os.path.join(ev, f"{tag}.json"), "w"), indent=1)
    print(json.dumps(dict(bundle=b, hops=total, K=info["K"], bit=man["sha256"]["bit"][:16])))


if __name__ == "__main__":
    main()
