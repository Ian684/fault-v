"""G7: end-to-end run of the Fault-V 2.0 SoC on a frozen model (compile -> firmware -> RTL sim -> oracle check).

  python run_soc.py <name> <model.json> <hop> <stream.npy|random> <n_hops> [--P=1] [--seed=5] [--max-cycles=N]
                   [--fw-flags=-DFAST_GAP] [--rtl-params=SEQ_QD:4,SEQ_W:10] [--core=v1_zmmul] [--fw-bytes=2048]
                   [--swap=soc/fv2_mem.sv:mutants/x.sv] [--tool=mutants/fv2c_x.py]   (G7 E34 negative controls)
                   [--sram=fpga]  (SRAM macro model -> rtl/fpga/sky130_sram_fpga.sv, the model the DSE synthesizes)
                   [--tb=board]   (G8: drive the SoC through the board payload rtl/board/fv2_board_impl.sv over AXI-Lite,
                                   as the PS host does; also checks the hardware CRC/count receipts)
                   [--prepare-only=1] (G8: compile + firmware + boot images, no simulation)
Steps: tools/fv2c.py (layout, config, budget) -> runtime/fw2/build.sh (WSL riscv gcc, RV32I+Zmmul) -> boot images
(IMEM; DMEM = model image + firmware .data at the firmware region; scratchpad) -> xsim of tb_soc.sv with the 2.0 RTL
set -> every hop's K logits and class compared with Oracle.window() (full recomputation) -> cycles per hop.
Writes work_<name>/result.json. Evidence class: SIM (RTL of the whole SoC, behavioural SRAM macro models).
"""
import json
import os
import re
import statistics
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle  # noqa: E402

VIV = r"D:\Xilinx\Vivado\2022.2\bin"
PY = sys.executable


def wslpath(p):
    p = os.path.abspath(p)
    return "/mnt/" + p[0].lower() + p[2:].replace("\\", "/")


def rtl_files(core="v1_zmmul_p", swap=None, sram="macro", tb="soc"):
    r = os.path.join(V2, "rtl")
    z = os.path.join(r, core)
    order = ["fault_v_pkg.sv", "a_stream_pkg.sv"]
    files = [os.path.join(z, f) for f in order] + sorted(
        os.path.join(z, f) for f in os.listdir(z) if f.endswith(".sv") and f not in order + ["fault_v_soc.sv"])
    files += [os.path.join(r, p) for p in ("feed/fv2_dot_engine2.sv", "state/fv2_ring_chk.sv", "bounds/fv2_cert_unit.sv",
                                           "state/fv2_seq.sv", "soc/fv2_mem.sv", "soc/fv2_mmio.sv", "soc/fv2_soc.sv")]
    files += [os.path.join(REPO, "final", "design", "macros", "model.v") if sram == "macro" else
              os.path.join(r, "fpga", "sky130_sram_fpga.sv")]
    files += [os.path.join(HERE, "tb_soc.sv")] if tb == "soc" else [os.path.join(r, "board", "fv2_board_impl.sv"),
                                                                    os.path.join(V2, "verify", "board", "tb_board.sv")]
    if swap:                                  # rtl-relative file -> replacement (relative to this directory)
        orig, rep = swap.split(":")
        o = os.path.join(r, orig)
        assert o in files, swap
        files[files.index(o)] = os.path.join(HERE, rep)
    return files


def top_wrapper(work, params, tb="soc"):
    """Vivado .bat wrappers split arguments on '=', so RTL parameters go through a generated top."""
    ps = ", ".join(f".{k}({v})" for k, v in params.items())
    open(os.path.join(work, "tb_top.sv"), "w").write(f"module tb_top; tb_{tb} #(" + ps + ") t(); endmodule\n")


def main():
    name, mpath, hop, spath, nh = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5])
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[6:] if a.startswith("--") and "=" in a}
    P = int(opt.get("P", 1))
    work = os.path.join(HERE, f"work_{name}")
    os.makedirs(work, exist_ok=True)
    comp = os.path.join(work, "compiled")
    params = dict(kv.split(":") for kv in opt["rtl-params"].split(",")) if opt.get("rtl-params") else {}
    core = opt.get("core", "v1_zmmul_p")
    fwb = int(opt.get("fw-bytes", 2048))
    tool = os.path.join(HERE, opt["tool"]) if opt.get("tool") else os.path.join(V2, "tools", "fv2c.py")
    r = subprocess.run([PY, tool, mpath, comp, f"--hop={hop}", f"--P={P}",
                        f"--W={params.get('SEQ_W', 16)}", f"--fw-bytes={opt.get('fw-bytes', 2048)}"],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("compile: " + r.stdout + r.stderr)
    r = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", wslpath(os.path.join(V2, "runtime", "fw2", "build.sh")),
                        wslpath(comp), opt.get("fw-flags", ""), str(fwb)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("firmware: " + r.stdout + r.stderr)
    man = json.load(open(os.path.join(comp, "manifest.json")))
    K = man["K"]
    # images
    imem = open(os.path.join(comp, "fw.imem.bin"), "rb").read()
    imem += b"\0" * (-len(imem) % 4)
    iw = [int.from_bytes(imem[i:i + 4], "little") for i in range(0, len(imem), 4)]
    open(os.path.join(work, "imem.hex"), "w").write("\n".join(f"{w:08x}" for w in iw) + "\n")
    dm = [int(l, 16) for l in open(os.path.join(comp, "dmem.hex"))]
    fwd = open(os.path.join(comp, "fw.data.bin"), "rb").read()
    fwd += b"\0" * (-len(fwd) % 4)
    base = (0x10004000 - fwb - 0x10000000) // 4
    for i in range(0, len(fwd), 4):
        assert dm[base + i // 4] == 0, "model image overlaps the firmware region"
        dm[base + i // 4] = int.from_bytes(fwd[i:i + 4], "little")
    open(os.path.join(work, "dmem.hex"), "w").write("\n".join(f"{w:08x}" for w in dm) + "\n")
    model = json.load(open(mpath))
    if spath == "random":
        x = np.random.default_rng(int(opt.get("seed", 5))).integers(-60, 61, nh * hop).astype(np.int64)
    else:
        x = np.load(spath).astype(np.int64)[: nh * hop]
    words = [int((x[i] & 0xFF) | (x[i + 1] & 0xFF) << 8 | (x[i + 2] & 0xFF) << 16 | (x[i + 3] & 0xFF) << 24)
             for i in range(0, nh * hop, 4)]
    open(os.path.join(work, "stream.hex"), "w").write("\n".join(f"{w:08x}" for w in words) + "\n")
    maxc = int(opt.get("max-cycles", nh * 400000 + 200000))
    open(os.path.join(work, "soc_args.txt"), "w").write(
        f"imem.hex {len(iw)} dmem.hex {os.path.relpath(os.path.join(comp, 'scratch.hex'), work)} stream.hex {len(words)} {nh} {K} {maxc}\n")
    if opt.get("prepare-only"):              # G8 make_bundle.py: images only (no simulation)
        print(json.dumps(dict(work=work, K=K, imem_words=len(iw), stream_words=len(words), budget=man["budget"])))
        return
    # sim
    if not os.path.exists(os.path.join(work, "xsim.dir", "tb_top")):
        tb = opt.get("tb", "soc")
        tparams = dict(params, HOP_WORDS=hop // 4) if tb == "board" else params
        top_wrapper(work, tparams, tb)
        r = subprocess.run([os.path.join(VIV, "xvlog.bat"), "--sv"] + rtl_files(core, opt.get("swap"), opt.get("sram", "macro"), tb) + ["tb_top.sv"], cwd=work,
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("xvlog: " + r.stdout[-3000:])
        r = subprocess.run([os.path.join(VIV, "xelab.bat"), "tb_top", "-s", "tb_top", "--debug", "off"], cwd=work,
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("xelab: " + r.stdout[-3000:])
    log = os.path.join(work, "soc.log")
    subprocess.run([os.path.join(VIV, "xsim.bat"), "tb_top", "-runall", "-log", log], cwd=work, capture_output=True)
    txt = open(log).read()
    outs = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", txt, re.M)]
    end = re.search(r"^END cycles=(\d+) seq_busy=(\d+) retired=(\d+) hops=(\d+)", txt, re.M)
    oracle = Oracle(model)
    res = dict(name=name, model=mpath, hop=hop, P=P, fw_flags=opt.get("fw-flags", ""), rtl_params=params, core=core, swap=opt.get("swap"), tool=opt.get("tool"), sram=opt.get("sram", "macro"), hops_requested=nh, budget=man["budget"], errors=[],
               timeout="TIMEOUT" in txt, halt=re.findall(r"^HALT.*", txt, re.M), seq_errors=re.findall(r"^SEQERR.*", txt, re.M), tb=opt.get("tb", "soc"),
               board=re.findall(r"^BOARD .*", txt, re.M))
    res["errors"] += re.findall(r"^ERROR.*", txt, re.M)
    hops, i = [], 0
    while i + K + 1 < len(outs) + 1 and i < len(outs):
        c0, w = outs[i]
        if w >> 24 != 0xF2:
            res["errors"].append(f"unexpected word {w:08x} at {i}")
            break
        h = w & 0xFFFFFF
        if i + K + 1 >= len(outs) + 0 and i + K + 1 > len(outs) - 0:
            pass
        if i + K + 1 >= len(outs):
            break
        logits = [v - (1 << 32) if v >> 31 else v for _, v in outs[i + 1:i + 1 + K]]
        cls = outs[i + 1 + K][1]
        t_end = h * hop + hop - 1
        ref = oracle.window(x[:t_end + 1], t_end)
        ok = logits == [int(z) for z in ref["logits"]] and cls == ref["cls"]
        hops.append(dict(hop=h, cycle=c0, ok=ok, cls=cls, ref_cls=int(ref["cls"])))
        if not ok:
            res["errors"].append(f"hop {h}: logits/class mismatch")
        i += K + 2
    cyc = [b["cycle"] - a["cycle"] for a, b in zip(hops, hops[1:])]
    res.update(hops_checked=len(hops), hops_ok=sum(h["ok"] for h in hops),
               steady_cycles_per_hop=statistics.median(cyc[4:]) if len(cyc) > 4 else (statistics.median(cyc) if cyc else None),
               cycles_per_hop=cyc, end=dict(zip(("cycles", "seq_busy", "retired", "hops"), map(int, end.groups()))) if end else None)
    res["verdict"] = "PASS" if (res["hops_checked"] == nh and res["hops_ok"] == nh and not res["errors"]
                                and not res["seq_errors"] and not res["timeout"]) else "FAIL"
    json.dump(res, open(os.path.join(work, "result.json"), "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("name", "verdict", "hops_checked", "hops_ok", "steady_cycles_per_hop", "errors", "seq_errors", "timeout", "halt")}))


if __name__ == "__main__":
    main()
