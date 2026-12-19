"""H2T5_K4_62 PL simulation. See RESULTS_H2T6.md for cases and controls."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "soc"))
import run_soc

BUILD = V2 / "fpga/h2t_board"
LIST = BUILD / "out/H2T5_K4_62/sources.list"
TB = HERE.parent / "board/tb_board.sv"
G8 = V2 / "evidence/g8/sim"
CERT = V2 / "benchmarks/g10/fv2c_cert1.py"
IRQ = HERE / "board_irq/start.S"
WSL = ["wsl", "-d", "Ubuntu-D", "--"]
GCC = "/usr/bin/riscv64-unknown-elf-gcc"


def sources(h2):
    # Only use the RTL suffixes of the archived build paths.
    files = [V2 / "rtl" / line.split("/rtl/")[1] for line in LIST.read_text().splitlines()
             if line.endswith((".sv", ".v"))]
    if h2:
        files = [Path(p) for p in run_soc.rtl_files(sram="fpga", tb="board")
                 if Path(p).name not in ("fault_v_asic_top.sv", TB.name)] + [files[-1]]
    return files + [TB]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_irq(work, negative, run):
    work.mkdir()
    version = run("gcc", WSL + [GCC, "-dumpfullversion"]).strip()
    if version != "13.2.0":
        raise ValueError(version)
    run("build", WSL + [GCC, "-march=rv32im_zicsr", "-mabi=ilp32", "-nostdlib",
                        "-nostartfiles", "-Wl,-Ttext=0,--no-relax", f"-DNEGATIVE={int(negative)}",
                        run_soc.wslpath(IRQ), "-o", "irq.elf"])
    run("objcopy", WSL + ["riscv64-unknown-elf-objcopy", "-O", "binary", "-j", ".text",
                          "irq.elf", "irq.bin"])
    words = np.fromfile(work / "irq.bin", dtype="<u4")
    np.savetxt(work / "imem.hex", words, fmt="%08x")
    for name, n in (("dmem", 4096), ("scratch", 1024), ("stream", 1)):
        (work / (name + ".hex")).write_text("00000000\n" * n)
    # One trigger in, one result out. Ask for two so the bench waits for EBREAK.
    (work / "soc_args.txt").write_text(
        f"imem.hex {len(words)} dmem.hex scratch.hex stream.hex 1 1 0 100000\n")


def prepare_model(root, model, stream, hop, nh, flags, b9):
    old = sys.argv, run_soc.HERE
    try:
        run_soc.HERE = str(root)
        sys.argv = ["run_soc.py", "sim", str(model), str(hop), str(stream), str(nh),
                    "--prepare-only=1", "--fw-flags=" + flags]
        if b9:
            sys.argv.append("--tool=" + str(CERT))
        run_soc.main()
    finally:
        sys.argv, run_soc.HERE = old
    args = root / "work_sim/soc_args.txt"
    fields = args.read_text().split()
    k = int(fields[7])
    if b9:
        fields[7] = str(k + 5)  # STAMP, status, three trailer words
    fields[3] = "compiled/scratch.hex"
    args.write_text(" ".join(fields) + "\n")
    return k


def outputs(log):
    return [(int(t), int(w, 16)) for t, w in re.findall(r"^OUT (\d+) (\w+)", log, re.M)]


def check_model(words, model, stream, hop, nh, k, b9):
    oracle = run_soc.Oracle(json.loads(model.read_text()))
    x = np.load(stream).astype(np.int64)
    stride = k + (7 if b9 else 2)
    if len(words) != nh * stride:
        raise ValueError(f"expected {nh * stride} words, got {len(words)}")
    classes = []
    for h in range(nh):
        frame = words[h * stride:(h + 1) * stride]
        if b9 and (frame[0] != 0xf3000000 + h or frame[-3] != 0xf4000000 + h):
            raise ValueError(f"bad stamps at {h}")
        t = (h + 1) * hop
        ref = oracle.window(x[:t], t - 1)
        expected = [int(v) & 0xffffffff for v in ref["logits"]]
        if b9 and not frame[-4] & 64:
            if not frame[-4] & 4:
                raise ValueError(f"uncertified class-only hop {h}")
            expected = [0x80000000] * k
        if frame[int(b9):int(b9)+k+2] != [0xf2000000+h, *expected, ref["cls"]]:
            raise ValueError(f"oracle mismatch at {h}")
        classes.append(int(ref["cls"]))
    return classes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["g8d_bsp", "g8d_f9", "c08", "c08_cert", "b9", "b9_cert", "irq", "masked"])
    parser.add_argument("--f9-stream", type=Path, help="alternate fault9 input for mismatch diagnosis")
    opt = parser.parse_args()
    case = opt.case
    if opt.f9_stream and case != "g8d_f9":
        parser.error("--f9-stream requires g8d_f9")
    irq = case in ("irq", "masked")
    b9 = case.startswith("b9")
    cert = int(case.endswith("_cert"))
    reg = int(case != "c08_cert")  # run.py soc leaves both request stages off
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = V2 / "evidence/runs" / f"h2t6_{case}_{stamp}_{uuid4().hex[:6]}"
    root.mkdir(parents=True)
    print(root, flush=True)
    paired = case in ("c08", "c08_cert", "b9_cert")
    inputs = [Path(__file__), Path(run_soc.__file__), LIST, BUILD / "build_h2t.tcl",
              BUILD / "builds_summary.txt", *sources(False)]
    if paired:
        inputs.extend(sources(True))
    hop = 4
    if irq:
        inputs.append(IRQ)
    else:
        base = G8 / (case if case.startswith("g8") else "g8d_bsp")
        cfg = json.loads(base.with_suffix(".json").read_text())
        model = (HERE.parent / "soc" / cfg["model"]).resolve()
        stream = V2.parents[1] / "data/derived/speech_tune_stream.npy"
        if case == "g8d_f9":
            stream = opt.f9_stream
            if stream is None:
                # e35_dse references an untracked stream_gap.npy. This tune prefix
                # reproduces every archived g8d_f9 word and timestamp.
                sys.path.insert(0, str(V2 / "models/cwru_pilot"))
                import data
                inputs.extend([Path(data.__file__), Path(data.DATA_DIR) / "187.mat"])
                stream = root / "stream_gap.npy"
        hop = cfg["hop"]
        nh = cfg["hops_requested"] if case.startswith("g8") else 12
        flags = "-DSTAMP -DCERT_HEAD" if b9 else cfg["fw_flags"]
        inputs.extend([model, stream, base.with_suffix(".json"), base.with_suffix(".log"),
                       V2 / "reference/oracle.py", V2 / "tools/fv2c.py", CERT,
                       *(V2 / "runtime/fw2").glob("*.*")])

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=V2.parent, text=True).strip()

    meta = dict(evidence="SIM", command=sys.orig_argv, commit=git("rev-parse", "HEAD"),
                dirty=git("status", "--porcelain").splitlines(), sha256={}, commands=[], verdict="FAIL")
    work = root / "work_sim"

    def run(name, cmd):
        meta["commands"].append(cmd)
        p = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (root / (name + ".log")).write_bytes(p.stdout)
        if p.returncode:
            raise RuntimeError(f"{name} exited {p.returncode}")
        return p.stdout.decode(errors="replace").replace("\r\n", "\n")

    try:
        if case == "g8d_f9" and opt.f9_stream is None:
            scale = json.loads(model.read_text())["input_scale"]
            np.save(stream, data.quantize_signal(data.load_recording(187)[:1024], scale))
        for p in sorted(set(inputs)):
            meta["sha256"][str(p)] = digest(p)
        if irq:
            prepare_irq(work, case == "masked", run)
        else:
            k = prepare_model(root, model, stream, hop, nh, flags, b9)
        top = work / "tb_top.sv"
        top.write_text(f"""module tb_top;
  tb_board #(.CPU_REQ_REG({reg}), .CPU_REQ_DEC({reg}), .SEQ_CERT({cert}), .HOP_WORDS({hop//4})) t();
  defparam t.dut.CAND_ID = 4;
  defparam t.dut.UART_CLKS_PER_BIT = 542;
  defparam t.dut.SEQ_CSCHEME = {cert};
  initial begin
    $display("CONFIG %d %d %d %d", t.dut.CAND_ID, t.dut.UART_CLKS_PER_BIT, t.dut.SEQ_CERT, t.dut.SEQ_CSCHEME);
    if (t.dut.CAND_ID != 4 || t.dut.UART_CLKS_PER_BIT != 542 ||
        t.dut.SEQ_CERT != {cert} || t.dut.SEQ_CSCHEME != {cert}) $fatal;
  end
endmodule
""")
        meta["boot"] = {str(p.relative_to(work)): digest(p) for p in
                        [top, work / "soc_args.txt", *work.rglob("*.hex")]}
        results = {}
        for target in (["h2t", "h2"] if paired else ["h2t"]):
            for tool, args in [
                ("xvlog", ["--sv", *map(str, sources(target == "h2")), top.name]),
                ("xelab", ["tb_top", "-s", target, "--debug", "off"]),
                ("xsim", [target, "-runall"])]:
                log = run(target + "_" + tool, [str(Path(run_soc.VIV) / (tool + ".bat")), *args])
            outs = outputs(log)
            words = [w for _, w in outs]
            crc = f"{zlib.crc32(np.array(words, dtype='<u4').tobytes()):08x}"
            end = re.search(r"^END cycles=(\d+)", log, re.M)
            consumed = (work / "soc_args.txt").read_text().split()[5]
            board = rf"^BOARD receipts crc={crc} count={len(words)} consumed={consumed} polls=\d+ errors=0"
            meta[target] = dict(crc=crc, count=len(words), cycles=int(end[1]) if end else None)
            meta[target]["halt"] = re.findall(r"^HALT cause=(\d+)", log, re.M)
            errors = re.findall(r"^(?:ERROR|TIMEOUT|SEQERR|FATAL).*", log, re.M)
            if errors or not end or not re.search(board, log, re.M):
                raise ValueError(f"board failure {errors}")
            if irq:
                if words != [0x600d0007] or "HALT cause=9" not in log:
                    raise ValueError(f"IRQ result {[hex(w) for w in words]}")
            else:
                if "HALT cause=" in log:
                    raise ValueError("unexpected halt")
                meta[target]["classes"] = check_model(words, model, stream, hop, nh, k, b9)
                if case.startswith("g8"):
                    ref = base.with_suffix(".log").read_text()
                    if outs != outputs(ref) or not re.search(board, ref, re.M) or int(end[1]) != cfg["end"]["cycles"]:
                        raise ValueError("G8 mismatch")
            results[target] = outs, meta[target]
        if paired and results["h2"] != results["h2t"]:
            raise ValueError("H2 mismatch")
        meta["verdict"] = "PASS"
    except (Exception, SystemExit) as exc:
        meta["error"] = str(exc)
        raise SystemExit(str(exc)) from exc
    finally:
        (root / "meta.json").write_text(json.dumps(meta, indent=2))
        print(meta["verdict"], meta.get("h2t"), flush=True)


if __name__ == "__main__":
    main()
