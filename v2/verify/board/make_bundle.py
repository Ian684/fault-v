"""G8: make a board bundle (everything the PYNQ host needs for one job, plus the identities the PC checks).

  python make_bundle.py <tag> <build_tag> <model.json> <hop> <stream.npy> <segments> [run_soc options...]
      build_tag : fpga/g8_board/out/<build_tag>/ (bit + hwh of a routed, timing-clean build)
      segments  : "<n_hops>x<count>" consecutive segments, each starting from a reset (e.g. 2000x6 = 12,000 hops)
      run_soc options: --fw-flags=..., --rtl-params=... (must match the build's generics)

Images come from verify/soc/run_soc.py --prepare-only (the same compiler/firmware/boot images the simulations use).
Bundle: ../data/derived/board/bundles/<tag>/ (outside the repo: holds derived audio). manifest.json there and a copy
in evidence/g8/bundles/<tag>.json record sha256 of every file.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(os.path.dirname(os.path.dirname(V2)), "data", "derived", "board", "bundles")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    tag, btag, mpath, hop, spath, segs = sys.argv[1:7]
    extra = sys.argv[7:]
    hop = int(hop)
    nseg_h, nseg = map(int, segs.split("x"))
    total = nseg_h * nseg
    soc = os.path.join(V2, "verify", "soc")
    r = subprocess.run([sys.executable, os.path.join(soc, "run_soc.py"), f"bundle_{tag}", os.path.abspath(mpath),
                        str(hop), os.path.abspath(spath), str(total), "--prepare-only=1"] + extra,
                       cwd=soc, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    info = json.loads(r.stdout.strip().splitlines()[-1])
    work = info["work"]
    b = os.path.join(OUT, tag)
    os.makedirs(b, exist_ok=True)
    bo = os.path.join(V2, "fpga", "g8_board", "out", btag)
    build = json.load(open(os.path.join(bo, "build.json")))
    if not build.get("pass"):
        raise SystemExit(f"build {btag} did not pass its checks; refusing to bundle it")
    gen = dict(g.split(":") for g in build.get("generics", []))
    build["cand_id"] = int(gen.get("CAND_ID", 0))
    # the firmware/images must be made for the same hardware parameters as the bitstream
    rtlp = dict(kv.split(":") for a in extra if a.startswith("--rtl-params=") for kv in a.split("=", 1)[1].split(","))
    for k in set(gen) - {"CAND_ID"}:
        if rtlp.get(k) != gen[k]:
            raise SystemExit(f"bundle images built with {k}={rtlp.get(k)} but bitstream has {k}={gen[k]}")
    shutil.copy(os.path.join(bo, f"{btag}.bit"), os.path.join(b, "fv2.bit"))
    shutil.copy(os.path.join(bo, f"{btag}.hwh"), os.path.join(b, "fv2.hwh"))
    for f in ("imem.hex", "dmem.hex"):
        shutil.copy(os.path.join(work, f), os.path.join(b, f))
    shutil.copy(os.path.join(work, "compiled", "scratch.hex"), os.path.join(b, "scratch.hex"))
    x = np.load(spath).astype(np.int8)[: total * hop]
    assert len(x) == total * hop, "stream too short"
    open(os.path.join(b, "stream.bin"), "wb").write(x.tobytes())
    for f in ("fv2_host.py",):
        shutil.copy(os.path.join(HERE, f), os.path.join(b, f))
    job = dict(bit="fv2.bit", hwh="fv2.hwh", imem="imem.hex", dmem="dmem.hex", scratch="scratch.hex",
               stream="stream.bin", hop=hop, K=info["K"], segments=[[i * nseg_h, nseg_h] for i in range(nseg)])
    json.dump(job, open(os.path.join(b, "job.json"), "w"), indent=1)
    files = ("fv2.bit", "fv2.hwh", "imem.hex", "dmem.hex", "scratch.hex", "stream.bin", "job.json", "fv2_host.py")
    man = dict(tag=tag, build=btag, build_result=build, model=os.path.relpath(os.path.abspath(mpath), V2).replace("\\", "/"),
               model_sha256=sha(mpath), stream_source=os.path.abspath(spath), run_soc_options=extra, hop=hop,
               K=info["K"], hops=total, segments=job["segments"], budget=info["budget"],
               sha256={k: sha(os.path.join(b, f)) for k, f in zip(("bit", "hwh", "imem", "dmem", "scratch", "stream", "job", "host"), files)})
    json.dump(man, open(os.path.join(b, "manifest.json"), "w"), indent=1)
    ev = os.path.join(V2, "evidence", "g8", "bundles")
    os.makedirs(ev, exist_ok=True)
    json.dump(man, open(os.path.join(ev, f"{tag}.json"), "w"), indent=1)
    print(json.dumps(dict(bundle=b, hops=total, K=info["K"], bit=man["sha256"]["bit"][:16])))


if __name__ == "__main__":
    main()
