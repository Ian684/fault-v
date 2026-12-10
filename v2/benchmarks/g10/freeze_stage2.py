"""G10 stage-2 freeze (ADR-0024 §1, ADR-0028). Run only after every exactness gate passed and with a clean tree.

  python freeze_stage2.py --b2=<tune_b2 run dir> <gate run dir>[:CFG,CFG...] [...]
      ":CFG,..." takes only those configurations' cells from that run (e.g. B9/B10 from a run whose other cells
      were superseded by a rerun); every taken cell must be OK, NOT_APPLICABLE or REJECTED_CAPACITY.

Updates registry.json in place: per-configuration hashes (git object ids of every source/RTL/firmware/tool path at HEAD,
external cores by commit, tool versions), workloads and units as amended by ADR-0028 (speech test speaker ids are
listed from the official file lists only, no audio is read), the gate runs, frozen: true. Then writes run_order.json
with analyze.py order. The caller commits both files: that commit is the stage-2 freeze.
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
EXT = os.path.join(os.path.dirname(REPO), "external")
PY = sys.executable


def git(*a, cwd=REPO):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def oid(path):
    return git("rev-parse", f"HEAD:{path}")


COMMON_V1 = ["v2/runtime/fw/fv2_fw_b1.c", "v2/runtime/fw/gen_fw.py", "v2/runtime/fw/link.ld",
             "v2/benchmarks/g10/run_v1.py", "v2/reference/oracle.py"]
COMMON_V2 = ["v2/runtime/fw2", "v2/tools/fv2c.py", "v2/rtl", "v2/verify/soc/tb_soc.sv", "v2/verify/soc/run_soc.py",
             "v2/benchmarks/g10/run_g10.py", "v2/reference/oracle.py"]
PATHS = {
    "B0": COMMON_V1 + ["final/design/rtl", "v2/verify/fw_v1/tb_fw.sv", "v2/verify/fw_v1/run_fw.py"],
    "B1": COMMON_V1 + ["final/design/rtl", "v2/verify/fw_v1/tb_fw.sv", "v2/verify/fw_v1/run_fw.py"],
    "B2": COMMON_V1 + ["final/design/rtl", "v2/verify/fw_v1/tb_fw.sv", "v2/verify/fw_v1/run_fw.py"],
    "B3": COMMON_V1 + ["v2/rtl/v1_zmmul_p", "v2/verify/fw_v1/tb_fw.sv", "v2/verify/fw_v1/run_fw.py"],
    "B4": COMMON_V1 + ["v2/verify/b4_picorv32"],
    "B5P": COMMON_V1 + ["v2/verify/b5_cv32e40p"],
    "B5": COMMON_V1 + ["v2/verify/b5_cv32e40p"],
    "B6": COMMON_V2, "B7": COMMON_V2 + ["v2/tools/fv2c_b7.py"], "B8": COMMON_V2 + ["v2/benchmarks/g10/fv2c_cert1.py",
          "v2/reference/cert_checker.py"], "B9": COMMON_V2 + ["v2/benchmarks/g10/fv2c_cert1.py",
          "v2/reference/cert_checker.py"], "B10": COMMON_V2,
}
FLAGS = {"B0": "rv32i -DPLAIN_C", "B1": "rv32i", "B2": "rv32i -DB2_ACCEL -DB2_L1/L2/LF per cell (b2_l)",
         "B3": "rv32i_zmmul -DPLAIN_C", "B4": "rv32im -DPLAIN_C", "B5P": "rv32im -DPLAIN_C",
         "B5": "rv32im -DPLAIN_C -DB5_XPULP",
         "B6": "-DSTAMP -DB6_DENSE -DB6_NCH=<per model>; K4 RTL", "B7": "-DSTAMP -DB7_SWSTATE; K4 RTL",
         "B8": "-DSTAMP -DCERT_HEAD -DB6_DENSE -DB6_NCH=<per model>; K4 RTL + SEQ_CERT=1 SEQ_CSCHEME=1; fv2c --cert=1",
         "B9": "-DSTAMP -DCERT_HEAD; K4 RTL + SEQ_CERT=1 SEQ_CSCHEME=1; fv2c --cert=1",
         "B10": "-DSTAMP (+ -DFAST_GAP on GAP heads); K4 RTL"}
PLATFORM = {"B0": "1.0 SoC (final/design/rtl)", "B1": "1.0 SoC (final/design/rtl)", "B2": "1.0 SoC (final/design/rtl)",
            "B3": "1.0 SoC with v1_zmmul_p", "B4": "PicoRV32 ef203c2b, 1.0 memory map",
            "B5P": "CV32E40P v1.8.3 COREV_PULP=0, 1.0 memory map", "B5": "CV32E40P v1.8.3 COREV_PULP=1, 1.0 memory map"}
EXTERNAL = {"B4": ("picorv32", "ef203c2b0a3fb793280f5114941416c425c5b461"),
            "B5P": ("cv32e40p", "360d272898d81806be3377193870dbf83a3ea79f"),
            "B5": ("cv32e40p", "360d272898d81806be3377193870dbf83a3ea79f")}
TOOLS = {"gcc": "riscv64-unknown-elf-gcc 13.2.0-11ubuntu1+12 (WSL Ubuntu-D)", "xsim": "Vivado 2022.2",
         "iverilog": "Icarus Verilog 12.0 (B4)"}


def speech_units():
    sys.path.insert(0, os.path.join(V2, "models", "speech_pilot"))
    import data
    os.environ["FAULTV2_UNSEAL_TEST"] = "1"                         # file names only: data.files lists, reads no audio
    by = {}
    for rel, _ in data.files("test"):
        by.setdefault(data.speaker(rel), []).append(rel)
    del os.environ["FAULTV2_UNSEAL_TEST"]
    spk = [s for s in sorted(by) if len(by[s]) >= 2][:30]          # same rule as data.streams("test")
    return {f"speech_test_{i:02d}": s for i, s in enumerate(spk)}


def main():
    st = git("status", "--porcelain", "--untracked-files=no")
    if st:
        raise SystemExit("tree not clean:\n" + st)
    b2dir = next(a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--b2="))
    sys.argv = [a for a in sys.argv if not a.startswith("--b2=")]
    b2 = json.load(open(os.path.join(b2dir, "choice.json")))["choice"]
    if None in b2.values():
        raise SystemExit(f"B2 tuning has a cell without an exact candidate: {b2}")
    regp = os.path.join(HERE, "registry.json")
    reg = json.load(open(regp))
    if reg.get("frozen"):
        raise SystemExit("already frozen")
    for c in reg["configs"]:
        if c["id"] == "B5":
            c["platform"] = PLATFORM["B5"]
    if not any(c["id"] == "B5P" for c in reg["configs"]):
        i = [c["id"] for c in reg["configs"]].index("B5")
        reg["configs"].insert(i, dict(id="B5P", platform=PLATFORM["B5P"], hashes=None))
    for c in reg["configs"]:
        cid = c["id"]
        c["platform"] = PLATFORM.get(cid, c["platform"])
        c["build"] = FLAGS[cid]
        h = {p: oid(p) for p in PATHS[cid]}
        if cid in EXTERNAL:
            n, want = EXTERNAL[cid]
            got = git("rev-parse", "HEAD", cwd=os.path.join(EXT, n))
            if got != want:
                raise SystemExit(f"{n} at {got}, expected {want}")
            h[f"external/{n}"] = got
        h["tools"] = TOOLS
        h["digest"] = hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()
        c["hashes"] = h
    v1 = ["B0", "B1", "B2", "B3", "B4", "B5P", "B5"]
    v2 = ["B6", "B7", "B8", "B9", "B10"]
    pu = [f"pu_test_{i}" for i in range(6)]
    f9 = [f"f9_test_{i}" for i in range(9)]
    for w in reg["workloads"]:
        if w["model"] == "kws10_primary_flat":
            w["configs"] = v2
            w["rejected_capacity"] = {c: "ADR-0027 §2" for c in v1}
        if w["model"] in ("pu3_flat", "pu3_gap"):
            w["configs"] = v1 + v2
    names = [w["model"] for w in reg["workloads"]]
    for m in ("f9_flat", "f9_gap"):
        if m not in names:
            reg["workloads"].append(dict(model=m, hops=[128], units=f9, configs=v1 + v2, domain="third (not a claim)"))
    reg["models"] = {
        "kws10_primary_flat": "models/speech_pilot/kws10_c/model_flat_s1.json",
        "kws10_gap": "models/speech_pilot/kws10_c_qat/model_gap_s2.json",
        "pu3_flat": "models/paderborn/pu3_r1/model_flat_s1.json",
        "pu3_gap": "models/paderborn/pu3_r1/model_gap_s3.json",
        "f9_flat": "models/cwru_pilot/fault9_v1/model_flat_s1.json",
        "f9_gap": "models/cwru_pilot/fault9_v1/model_gap_s2.json"}
    reg["model_oids"] = {k: oid("v2/" + p) for k, p in reg["models"].items()}
    reg["unit_map"] = {**speech_units(),
                       **{u: b for u, b in zip(pu, ["K005", "K006", "KA22", "KA30", "KI18", "KI21"])},
                       **{u: f"{c}/load3" for u, c in zip(f9, ["IR007", "IR014", "IR021", "B007", "B014", "B021",
                                                                "OR007@6", "OR014@6", "OR021@6"])}}
    reg["streams_rule"] = ("ADR-0028 §3: speech = all clips of the speaker (ADR-0024 §6); paderborn = the first "
                           "recording of the bearing in file order; fault9 = the load-3 recording; 2.0 runs at most "
                           "200 hops per unit for paderborn/fault9; 1.0/external runs as many hops as fit in DMEM "
                           "(at most 200, B0 at most 10)")
    for p in [("B5", "B10"), ("B5P", "B10")]:
        if list(p) not in reg["pairs"]:
            reg["pairs"].append(list(p))
    runs = [(a.rsplit(":", 1) if ":" in os.path.basename(a) else (a, None)) for a in sys.argv[1:]]
    reg["gate_runs"] = [os.path.relpath(d, V2).replace("\\", "/") + (f":{c}" if c else "") for d, c in runs]
    for d, c in runs:
        g = json.load(open(os.path.join(d, "gate.json"), encoding="utf-8"))
        if c:
            g = [s for s in g if s["cell"].split("_")[0] in c.split(",")]
            if not g:
                raise SystemExit(f"gate {d}: no cells for {c}")
        bad = [s for s in g if s["status"] not in ("OK", "NOT_APPLICABLE", "REJECTED_CAPACITY")]
        if bad:
            raise SystemExit(f"gate {d} not passed: {bad[:3]}")
    reg["b2_l"] = b2                                                  # per "<model>_<hop>" (ADR-0028 §2.5)
    reg["b2_tuning_run"] = os.path.relpath(b2dir, V2).replace("\\", "/")
    reg["frozen"] = True
    reg["frozen_at_commit"] = git("rev-parse", "HEAD")
    reg["adr"] = "ADR-0024, ADR-0028"
    json.dump(reg, open(regp, "w"), indent=1)
    want = reg["analysis"]["sha256"]
    got = hashlib.sha256(open(os.path.join(HERE, "analyze.py"), "rb").read().replace(b"\r\n", b"\n")).hexdigest()
    got_raw = hashlib.sha256(open(os.path.join(HERE, "analyze.py"), "rb").read()).hexdigest()
    if want not in (got, got_raw):
        raise SystemExit(f"analyze.py hash {got} != registered {want}")
    subprocess.run([PY, os.path.join(HERE, "analyze.py"), "order", regp, os.path.join(HERE, "run_order.json")], check=True)
    print("frozen; commit registry.json and run_order.json")


if __name__ == "__main__":
    main()
