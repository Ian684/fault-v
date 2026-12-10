"""Fault-V 2.0 target manifest for the PYNQ-Z2 K4_75 board target (proposal for owner approval).

  python make_target_manifest.py write  [--commit=HEAD]   -> v2/contracts/fv2-pynq-k4_75.target.json
  python make_target_manifest.py verify [manifest]          -> re-checks every binding, exit 0 only if all hold

Every repo file is bound by the sha256 of its Git object content at `hardware_commit` (read with `git show`, never
from the working tree), and `write` refuses if any bound path differs from that commit in the working tree. The
bit/HWH are not in Git (fpga/g8_board/out is ignored): they are bound by sha256 + size, and `write` checks that the
build's own sources.sha256 equals the Git content at the commit, so the bitstream was built from exactly these
sources. Line endings: Vivado read the CRLF working-tree bytes, Git stores LF; both hashes are recorded, and the
working tree is required clean, so they are the same content. The recovery image (1.0 demo overlay) is read from Git commit 14f0b9d. Nothing here programs a board.
"""
import hashlib
import json
import os
import subprocess
import sys

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(V2)
OUT = os.path.join(V2, "contracts", "fv2-pynq-k4_75.target.json")
BUILD = os.path.join(V2, "fpga", "g8_board", "out", "K4_75")
DEMO_COMMIT = "14f0b9de02012fca4645cbf0fea5003b7c27914c"
DEMO = "demo/fault-v-cnn-demo-v1.0/cnn_build/fault_v_extension_c"

BOUND = {  # role -> repo paths (relative to the repo root)
    "abi": ["v2/spec/abi_v1.md"],
    "numeric": ["v2/spec/numeric_contract.md", "v2/spec/theorem_R.md", "v2/spec/cert_theorem.md",
                "v2/reference/oracle.py"],
    "compiler": ["v2/tools/fv2c.py"],
    "firmware": ["v2/runtime/fw2/build.sh", "v2/runtime/fw2/crt0.S", "v2/runtime/fw2/link.ld",
                 "v2/runtime/fw2/fv2_main.c"],
    "board_host": ["v2/verify/board/fv2_host.py", "v2/verify/board/make_bundle.py",
                   "v2/verify/board/verify_receipts.py", "v2/verify/board/board_run.ps1",
                   "v2/verify/board/tb_board.sv"],
    "generator": ["v2/scripts/make_target_manifest.py"],
}


def git(*a, binary=False):
    r = subprocess.run(["git", *a], cwd=REPO, capture_output=True)
    if r.returncode:
        raise SystemExit("git %s: %s" % (" ".join(a), r.stderr.decode(errors="replace")))
    return r.stdout if binary else r.stdout.decode().strip()


def blob_sha(commit, path):
    return hashlib.sha256(git("show", f"{commit}:{path}", binary=True)).hexdigest()


def fsha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def build_sources():
    rows = []
    for line in open(os.path.join(BUILD, "sources.sha256"), encoding="utf-8"):
        p = line.split()
        if len(p) >= 2:
            rows.append((p[0], "v2/" + p[-1]))
    return rows


def make(commit):
    commit = git("rev-parse", commit)
    paths = [p for v in BOUND.values() for p in v] + [p for _, p in build_sources()]
    dirty = git("status", "--porcelain", "--", *paths)
    if dirty:
        raise SystemExit("bound paths differ from the working tree / are uncommitted:\n" + dirty)
    if git("rev-parse", "HEAD") != commit:
        raise SystemExit("write only at HEAD (the working-tree check is against HEAD)")
    src = {}
    for want, path in build_sources():
        wt = fsha(os.path.join(REPO, path))  # the bytes Vivado read (CRLF checkout); Git stores LF
        if wt != want:
            raise SystemExit(f"K4_75 was built from a different {path}: build {want[:12]} vs worktree {wt[:12]}")
        src[path] = {"git_blob_sha256": blob_sha(commit, path), "built_bytes_sha256": want}
    b = json.load(open(os.path.join(BUILD, "build.json"), encoding="utf-8"))
    bit, hwh = os.path.join(BUILD, "K4_75.bit"), os.path.join(BUILD, "K4_75.hwh")
    assert fsha(bit) == b["bit_sha256"] and fsha(hwh) == b["hwh_sha256"], "bit/hwh differ from build.json"
    assert b["pass"] and b["timing_ok"] and b["drc_errors"] == 0, "build is not a clean pass"
    m = {
        "schema": "fv2-target-manifest/1.0.0",
        "id": "fv2-pynq-k4_75",
        "status": "PROPOSED",
        "owner_approval": {"approved": False, "by": None, "date": None,
                           "note": "Only the project owner can approve. Record the approval in an ADR, then set "
                                   "approved/by/date in a new commit and re-run verify."},
        "hardware_repo": "local only: E:/Codex/Fault_V2_Diamond/fault-v (never pushed)",
        "hardware_commit": commit,
        "evidence_class": "BOARD_MEASURED for the G8 receipts it cites; everything else is SIM or SYNTH as stated",
        "isa": {
            "march": "rv32i_zmmul", "xlen": 32, "endianness": "little", "reset_pc": 0,
            "base": "the Fault-V 1.0 RV32I decoder, unchanged except four Zmmul rows (v2/rtl/v1_zmmul_p/decoder.sv)",
            "zmmul": ["MUL", "MULH", "MULHSU", "MULHU"],
            "zmmul_note": "pipelined multiply states ST_MUL_A/B/C (ADR-0019); no divide, no CSRs, no interrupts",
            "custom_opcode": "0x0B (custom-0)",
            "custom": {"funct7=0": {"0": "DOT4", "1": "MUL16", "2": "ADDSAT", "3": "QNT8"},
                       "funct7=1": {"0": "DOT4ACC", "1": "MAC16", "2": "ADD8SAT", "3": "SUB8SAT", "4": "RQNT8",
                                    "5": "DOT2SAT", "6": "DOT8", "7": "DOT4SU"}},
            "custom_semantics": "identical to Fault-V 1.0 (same custom_exec.sv role); see the 1.0 contract",
            "halt_causes": {"illegal": 1, "instruction_alignment": 2, "fetch_access": 3, "load_alignment": 4,
                            "store_alignment": 5, "load_access": 6, "store_access": 7, "ecall": 8, "ebreak": 9,
                            "internal": 10},
        },
        "abi": {
            "id": "fv2-abi-v1", "c_abi": "ilp32", "spec": "v2/spec/abi_v1.md",
            "toolchain": "riscv64-unknown-elf-gcc 13.2.0, -march=rv32i_zmmul -mabi=ilp32 -O2 -ffreestanding "
                         "-nostdlib -nostartfiles, linked with v2/runtime/fw2/link.ld + crt0.S, -lgcc",
            "memory_map": {"imem": ["0x00000000", 16384], "dmem": ["0x10000000", 16384],
                           "scratchpad": ["0x10010000", 4096], "program_status": ["0x20000000", 4],
                           "sequencer_mmio": ["0x20001000", 4096], "stream_io": ["0x20002000", 16]},
            "firmware_region": "top 2048 B of DMEM (.data/.rodata/.bss/stack, >= 768 B stack asserted by link.ld)",
            "user_firmware": "any ilp32 image that fits IMEM (.text) and the firmware DMEM region; images are "
                             "word lists (imem.hex 4096 w, dmem.hex 4096 w, scratch.hex 1024 w)",
        },
        "boot": {
            "method": "AXI4-Lite word loader in the PL wrapper (rtl/board/fv2_board_impl.sv), SoC held in reset",
            "sequence": ["CTRL=2 (hold SoC in reset, clear FIFOs, counters, CRC, sticky errors)",
                         "for each word: BOOT_ADDR=<CPU byte address>, BOOT_DATA=<word> (IMEM 0x0.., DMEM "
                         "0x10000000.., scratchpad 0x10010000..)",
                         "check STAT[1] boot_busy=0 and STAT[7] boot_error=0", "CTRL=1 (release reset, run from PC 0)"],
            "rejections": "a boot write while running, while busy or to a bad address is dropped and sets sticky "
                          "boot_error; the AXI bus never stalls",
            "end_of_program": "EBREAK -> STAT[0] halted, STAT[23:16] halt_cause=9; firmware errors write "
                              "0xEE000000|status to the stream then EBREAK",
        },
        "numeric": {
            "id": "faultv2-int8-causal-conv1d-v0", "spec": "v2/spec/numeric_contract.md",
            "reference": "v2/reference/oracle.py (independent of the hardware; every SIM/board hop compared bit-exact)",
            "rules": ["int8 activations and weights, int32 bias and accumulators",
                      "global-time causal convolution, zero only at negative indices, epoch restarts at reset",
                      "requantisation = 1.0 RQNT8: acc*M exact (M int16, 0<sh<=31), round half away from zero, "
                      "clamp [-128,127], then ReLU",
                      "FC2 logits exact int32, class = argmax with ties to the lowest index",
                      "hop must be a positive multiple of the total stride S, else REJECTED (never approximated)"],
            "known_gap": "the numeric_contract.md header still reads 'DRAFT for G0'; the semantics bound here are "
                         "the ones the G1 freeze and all later gates used (oracle.py at this commit)",
        },
        "stream": {
            "input": "IN_DATA (0x10): one 32-bit word = 4 int8 samples, sample t in byte (t mod 4); FIFO depth "
                     "512 words; the SoC reads them from stream_io +0x0",
            "output_record": "per hop K+2 words: 0xF2000000|hop_index, K int32 logits, class (fw2 protocol, "
                             "abi_v1.md section 5)",
            "segments": "each segment starts from reset + boot (new epoch); hop index restarts at 0",
        },
        "counters": {
            "pl_registers": {"0x00": "CTRL", "0x04": "STAT", "0x08": "BOOT_ADDR", "0x0C": "BOOT_DATA",
                             "0x10": "IN_DATA", "0x14": "IN_LEVEL", "0x18": "OUT_TS (cycle stamp of head word)",
                             "0x1C": "OUT_DATA (pops)", "0x20": "OUT_LEVEL", "0x24": "CYCLE_LO",
                             "0x28": "CYCLE_HI (latched on CYCLE_LO read)", "0x2C": "OUT_CRC (zlib CRC-32 of "
                             "every result word, little-endian bytes)", "0x30": "OUT_COUNT", "0x34": "IN_CONSUMED",
                             "0x38": "PROGRAM_STATUS", "0x3C": "ID", "0x40": "CAND_ID", "0x44": "PARAMS",
                             "0x48": "SEQ_BUSY_CYCLES", "0x4C": "IN_PUSHED"},
            "base_address": "0x43C00000 (PS M_AXI_GP0), span 0x10000",
            "cycle_domain": "all counters count FCLK0 cycles of the PL SoC while CTRL.run=1",
            "not_on_board": "the engine MAC counter of G10 (ADR-0028 4a) exists only in the SIM testbench",
        },
        "board": {
            "device": "PYNQ-Z2, xc7z020clg400-1", "vivado": "2022.2", "candidate": "K4_75",
            "generics": b["generics"], "fclk0_mhz": 76.923077, "requested_mhz": b["requested_mhz"],
            "expected_registers": {"ID": "0xF2B00100", "CAND_ID": 4, "PARAMS": "0x90083128"},
            "bitstream": {"file": "v2/fpga/g8_board/out/K4_75/K4_75.bit (not in Git)", "sha256": b["bit_sha256"],
                          "bytes": os.path.getsize(bit)},
            "hwh": {"file": "v2/fpga/g8_board/out/K4_75/K4_75.hwh (not in Git)", "sha256": b["hwh_sha256"],
                    "bytes": os.path.getsize(hwh)},
            "build_json_sha256": fsha(os.path.join(BUILD, "build.json")),
            "sources_sha256_file": fsha(os.path.join(BUILD, "sources.sha256")),
            "timing": {"wns_ns": b["wns"], "whs_ns": b["whs"], "drc_errors": b["drc_errors"]},
            "utilisation": {k: v["used"] for k, v in b["util"].items()},
            "programming": "PYNQ Overlay(<bit>) with the .hwh beside it, as root (verify/board/fv2_host.py); "
                           "volatile PL configuration only, no QSPI/SD boot image is written",
            "board_evidence": ["v2/evidence/g8/board/K4_75_speech_test/ (12,000 windows 0 mismatches; 30-minute "
                               "stress 1,420,000 windows, 710 reset/stream cycles, 0 mismatches)", "G08_REPORT.md 5.1"],
        },
        "recovery": {
            "in_session": ["on identity mismatch (bit/hwh sha256, ID, CAND_ID, PARAMS, FCLK0), missing end record, "
                           "timeout, sticky error or repeated MMIO error: stop the job, keep every log and receipt",
                           "write CTRL=2: SoC held in reset, FIFOs/counters/errors cleared; the bus cannot hang "
                           "because rejected writes are dropped"],
            "restore_1_0": {"method": "load the 1.0 demo overlay with PYNQ Overlay(), then run its own demo check",
                            "commit": DEMO_COMMIT,
                            "bit": {"path": DEMO + ".bit", "sha256": blob_sha(DEMO_COMMIT, DEMO + ".bit")},
                            "hwh": {"path": DEMO + ".hwh", "sha256": blob_sha(DEMO_COMMIT, DEMO + ".hwh")},
                            "verified": "2026-12-05 on the same board right after K4_75: demo.py --live "
                                        "--stress-rounds 5, 20/20 PASS (v2/evidence/g8/board/demo_v10/)"},
            "cold": "power-cycle the board: the PL configuration is volatile, so K4_75 is gone after reboot "
                    "(what the PYNQ image loads at boot was not checked here)",
            "access_cleanup": "the owner removes the temporary G8 access on the board: "
                              "sudo rm /etc/sudoers.d/fv2 and the fv2board line in ~/.ssh/authorized_keys",
        },
        "scope_limits": [
            "this target is the G8 board candidate K4_75 (2.0 SoC with the v1_zmmul_p host core, sequencer, ring "
            "checker, dot engine and certificate unit); later G9 ASIC and G10 B0-B10 baselines are SIM/SYNTH/ROUTED "
            "only and are not part of this board target",
            "no board throughput claim: the Python host limits the board to about 1.2 ms per hop (G8)",
            "the board has no RTC; receipt times come from the PC",
        ],
        "bound_files": {role: {p: blob_sha(commit, p) for p in ps} for role, ps in BOUND.items()},
        "bitstream_sources": src,
    }
    return m


def check(m):
    errs = []
    c = m["hardware_commit"]
    srcs = {p: v["git_blob_sha256"] for p, v in m["bitstream_sources"].items()}
    for role, d in list(m["bound_files"].items()) + [("bitstream_sources", srcs)]:
        for p, h in d.items():
            if blob_sha(c, p) != h:
                errs.append(f"{role}: {p} differs at {c[:12]}")
    for _, path in build_sources():
        if m["bitstream_sources"].get(path) is None:
            errs.append(f"build source {path} not bound")
    for key, fn in (("bitstream", "K4_75.bit"), ("hwh", "K4_75.hwh")):
        p = os.path.join(BUILD, fn)
        if not os.path.exists(p):
            errs.append(f"{fn} missing locally (cannot check)")
        elif fsha(p) != m["board"][key]["sha256"] or os.path.getsize(p) != m["board"][key]["bytes"]:
            errs.append(f"{fn} differs from the manifest")
    r = m["recovery"]["restore_1_0"]
    for k in ("bit", "hwh"):
        if blob_sha(r["commit"], r[k]["path"]) != r[k]["sha256"]:
            errs.append(f"recovery {k} differs")
    return errs


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "write":
        commit = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--commit=")), "HEAD")
        m = make(commit)
        errs = check(m)
        if errs:
            raise SystemExit("\n".join(errs))
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(m, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print("wrote", OUT, "sha256", fsha(OUT))
    elif cmd == "verify":
        p = sys.argv[2] if len(sys.argv) > 2 else OUT
        m = json.load(open(p, encoding="utf-8"))
        errs = check(m)
        n = sum(len(d) for d in m["bound_files"].values()) + len(m["bitstream_sources"])
        print(("FAIL\n" + "\n".join(errs)) if errs else
              f"OK {m['id']} commit {m['hardware_commit'][:12]}: {n} files, bit/hwh, recovery image; "
              f"status {m['status']}, approved={m['owner_approval']['approved']}")
        sys.exit(1 if errs else 0)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
