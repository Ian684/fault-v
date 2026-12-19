"""Fault-V 2.0 target manifest for the PYNQ-Z2 H2T board target at 62.5 MHz (owner approval 2026-12-19, ADR-0035).

  python make_target_manifest_h2t.py write            -> v2/contracts/fv2-pynq-h2t-k4_62.target.json (at HEAD only)
  python make_target_manifest_h2t.py verify [manifest] -> re-checks every binding, exit 0 only if all hold

Same binding rules as make_target_manifest.py (K4_75), whose helpers are imported and which is not changed: every repo
file is bound by the sha256 of its Git object at `hardware_commit`; the bitstream and HWH (not in Git) by sha256 + size;
`write` refuses unless every build input recorded in out/H2T5_K4_62_main/sources.sha256 equals the working tree and
HEAD. Version 2 (2026-12-19): the board run passed (BOARD_MEASURED receipts bound below) and the status is APPROVED.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_target_manifest import REPO, V2, git, blob_sha, fsha  # noqa: E402  (K4_75 generator, unchanged)

sys.path.insert(0, os.path.join(V2, "fpga", "g8_board"))
from collect import tcl_list  # noqa: E402  (Tcl dict parser of the G8 sweep)

TAG = "H2T5_K4_62_main"
OUT = os.path.join(V2, "contracts", "fv2-pynq-h2t-k4_62.target.json")
BUILD = os.path.join(V2, "fpga", "h2t_board", "out", TAG)
BUILD_COMMIT = "2dd55951b6ec82a119544f67fe872b2350d4f955"   # clean tree the bitstream was built from

BOUND = {  # role -> repo paths
    "arch": ["v2/spec/h2t_arch.md"],
    "abi": ["v2/spec/abi_v1.md"],
    "numeric": ["v2/spec/numeric_contract.md", "v2/spec/theorem_R.md", "v2/spec/cert_theorem.md",
                "v2/reference/oracle.py"],
    "compiler": ["v2/tools/fv2c.py"],
    "firmware": ["v2/runtime/fw2/build.sh", "v2/runtime/fw2/crt0.S", "v2/runtime/fw2/link.ld",
                 "v2/runtime/fw2/fv2_main.c"],
    "irq_selftest": ["v2/verify/h2t/board_irq/start.S", "v2/verify/h2t/run_board_sim.py"],
    "board_host": ["v2/verify/board/fv2_host.py", "v2/verify/board/make_bundle.py",
                   "v2/verify/board/verify_receipts.py", "v2/verify/board/board_run.ps1",
                   "v2/verify/board/tb_board.sv", "v2/verify/h2t/make_bundle_h2t.py",
                   "v2/verify/h2t/board_run_h2t.ps1", "v2/verify/h2t/board_irq_host.py"],
    "board_evidence": [
        "v2/evidence/h2t_board/board/H2T62_speech_test/receipts_20261219T102947Z.jsonl",
        "v2/evidence/h2t_board/board/H2T62_speech_test/summary_20261219T102947Z.json",
        "v2/evidence/h2t_board/board/H2T62_speech_test/RUN_NOTES.md",
        "v2/evidence/h2t_board/board/H2T62_speech_test/summary_stress_20260930T104617Z.json",
        "v2/evidence/h2t_board/board/H2T62_speech_test/receipts_stress_20260930T104617Z.EXTERNAL.txt",
        "v2/evidence/h2t_board/board/H2T62_c08/receipts_c08_20260930T111741Z.jsonl",
        "v2/evidence/h2t_board/board/H2T62_c08/summary_c08_20260930T111741Z.json",
        "v2/evidence/h2t_board/board/irq/irq_receipt_20260930T111749Z.json",
        "v2/evidence/h2t_board/board/RUN_NOTES_c08_irq_stress.md",
        "v2/evidence/h2t_board/bundles/H2T62_speech_test.json",
        "v2/evidence/h2t_board/bundles/H2T62_c08.json"],
    "generator": ["v2/scripts/make_target_manifest_h2t.py", "v2/scripts/make_target_manifest.py",
                  "v2/fpga/g8_board/collect.py"],
    "decision": ["v2/docs/research/ADR/ADR-0035-h2t-board-target.md"],
}
EXPECTED_PARAMS = 0x90083128  # {CPU_REQ_DEC 1, SEQ_W 16, SEQ_QD 8, SEQ_P 1, CPU_REQ_REG 1, SEQ_CERT 0, V1SOC 0, IN_AW 9, OUT_AW 8}


def params_word(g):
    return ((g["CPU_REQ_DEC"] << 31) | (g["SEQ_W"] << 24) | (g["SEQ_QD"] << 16) | (g["SEQ_P"] << 13)
            | (g["CPU_REQ_REG"] << 12) | (g["SEQ_CERT"] << 11) | (g["V1SOC"] << 10) | (g["IN_AW"] << 5) | g["OUT_AW"])


def build_info():
    raw = tcl_list(open(os.path.join(BUILD, "build.tcl.dict"), encoding="utf-8").read())
    d = dict(zip(raw[::2], raw[1::2]))
    util = tcl_list(d["util"])
    util = {util[i]: int(tcl_list(util[i + 1])[0]) for i in range(0, len(util), 2)}
    gens = dict(kv.split(":") for kv in tcl_list(d["generics"]))
    assert d["pass"] == "1" and d["timing_ok"] == "1" and d["drc_errors"] == "0", "build is not a clean pass"
    return d, util, {k: int(v) for k, v in gens.items()}


def build_sources():
    rows = []
    for line in open(os.path.join(BUILD, "sources.sha256"), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        wt, gb, path = line.split()
        rows.append((wt, gb, path))
    return rows


def make():
    commit = git("rev-parse", "HEAD")
    paths = [p for v in BOUND.values() for p in v] + [p for _, _, p in build_sources()]
    dirty = git("status", "--porcelain", "--", *paths)
    if dirty:
        raise SystemExit("bound paths differ from the working tree / are uncommitted:\n" + dirty)
    src = {}
    for wt, gb, path in build_sources():
        if fsha(os.path.join(REPO, path)) != wt:
            raise SystemExit(f"{TAG} was built from a different {path}")
        if blob_sha(commit, path) != gb or blob_sha(BUILD_COMMIT, path) != gb:
            raise SystemExit(f"{path} changed since the build commit {BUILD_COMMIT[:12]}")
        src[path] = {"git_blob_sha256": gb, "built_bytes_sha256": wt}
    d, util, gens = build_info()
    g = {"CPU_REQ_DEC": gens["CPU_REQ_DEC"], "SEQ_W": 16, "SEQ_QD": 8, "SEQ_P": 1, "CPU_REQ_REG": gens["CPU_REQ_REG"],
         "SEQ_CERT": gens.get("SEQ_CERT", 0), "V1SOC": 0, "IN_AW": 9, "OUT_AW": 8}
    assert params_word(g) == EXPECTED_PARAMS, hex(params_word(g))
    bit, hwh = os.path.join(BUILD, TAG + ".bit"), os.path.join(BUILD, TAG + ".hwh")
    m = {
        "schema": "fv2-target-manifest/1.0.0",
        "id": "fv2-pynq-h2t-k4_62",
        "status": "APPROVED",
        "manifest_version": 2,
        "status_history": ["2026-12-19 APPROVED_PRE_BOARD at 5aeb87b (owner approval, SIM + Vivado timing only)",
                           "2026-12-19 APPROVED after the board run below passed (ADR-0035)"],
        "owner_approval": {
            "approved": True, "by": "project owner", "date": "2026-12-19",
            "note": "Approved in the Fault_V2_Diamond session (reply: 核准) after the draft "
                    "v2/docs/proposals/H2T_TARGET_62_DRAFT.md; recorded in ADR-0035. Approval covers the target "
                    "definition; it is a second, opt-in target. fv2-pynq-k4_75 stays the default and stays pinned.",
        },
        "hardware_repo": "local only: E:/Codex/Fault_V2_Diamond/fault-v (never pushed)",
        "hardware_commit": commit,
        "bitstream_build_commit": BUILD_COMMIT,
        "evidence_class": "BOARD_MEASURED (board_run below, PYNQ-Z2 at 62.5 MHz), plus SIM (RTL through the "
                          "unchanged PL wrapper) and Vivado timing for the build",
        "isa": {
            "march": "rv32im_zicsr", "xlen": 32, "endianness": "little", "reset_pc": 0,
            "spec": "v2/spec/h2t_arch.md (v0.5.0)",
            "privilege": "M and U; no S-mode, no delegation; PMP 16 entries (G=0)",
            "custom_opcode": "0x0B (custom-0), the same 12 ops, encodings and semantics as fv2-pynq-k4_75",
            "divide": "DIV, DIVU, REM, REMU (multi-cycle)",
            "modes": "halt-on-trap ON at reset (mfvhalt CSR 0x7C0 bit 0): every trap halts with the K4_75 "
                     "halt_cause values; software may clear it (csrci 0x7C0,1) to take precise traps instead",
            "halt_causes": {"illegal": 1, "instruction_alignment": 2, "fetch_access": 3, "load_alignment": 4,
                            "store_alignment": 5, "load_access": 6, "store_access": 7, "ecall": 8, "ebreak": 9,
                            "internal": 10},
            "halt_mode_vs_k4_75": "identical except the seven sequencer cases of h2t_arch §2 (owner decision "
                                  "2026-12-17); on this build (SEQ_CERT 0) that includes: a store to sequencer "
                                  "+0x408/+0x40C halts with store_access (7) on H2T, K4_75 acknowledges it, so "
                                  "CERT firmware (B9) halts at boot here",
            "interrupts": "CLINT 0x02000000 (msip, mtimecmp, mtime), PLIC 0x0C000000 (8 sources, one M context); "
                          "MEIP is registered: one cycle after the PLIC state; a claim may return 0 and the handler "
                          "must then not complete (h2t_arch v0.5.0 §5, §6.2)",
        },
        "abi": {
            "id": "fv2-abi-v1", "c_abi": "ilp32", "spec": "v2/spec/abi_v1.md",
            "toolchain": "riscv64-unknown-elf-gcc 13.2.0, -march=rv32im_zicsr -mabi=ilp32; fw2 images built for "
                         "rv32i_zmmul also run (subset)",
            "memory_map": {"imem": ["0x00000000", 16384], "dmem": ["0x10000000", 16384],
                           "scratchpad": ["0x10010000", 4096], "clint": ["0x02000000", 65536],
                           "plic": ["0x0C000000", 4194304], "program_status": ["0x20000000", 4],
                           "uart": ["0x20000100", 12], "gpio": ["0x20000200", 12],
                           "sequencer_mmio": ["0x20001000", 4096], "stream_io": ["0x20002000", 16]},
            "not_on_this_board": "the PL wrapper ties gpio_in to 0 and has no UART RX pin: those PLIC sources "
                                 "never fire here; timer, software and sequencer interrupts work",
        },
        "boot": "as fv2-pynq-k4_75: same PL wrapper rtl/board/fv2_board_impl.sv, same AXI register map and boot "
                "sequence, base 0x43C00000",
        "numeric": {"id": "faultv2-int8-causal-conv1d-v0", "spec": "v2/spec/numeric_contract.md",
                    "reference": "v2/reference/oracle.py", "note": "unchanged from fv2-pynq-k4_75"},
        "board": {
            "device": "PYNQ-Z2, xc7z020clg400-1", "vivado": d["vivado"], "build_tag": TAG,
            "generics": gens, "fclk0_mhz": float(d["actual_mhz"]), "requested_mhz": float(d["requested_mhz"]),
            "expected_registers": {"ID": "0xF2B00100", "CAND_ID": gens["CAND_ID"],
                                   "PARAMS": "0x%08X" % EXPECTED_PARAMS},
            "bitstream": {"file": f"v2/fpga/h2t_board/out/{TAG}/{TAG}.bit (not in Git)", "sha256": fsha(bit),
                          "bytes": os.path.getsize(bit)},
            "hwh": {"file": f"v2/fpga/h2t_board/out/{TAG}/{TAG}.hwh (not in Git)", "sha256": fsha(hwh),
                    "bytes": os.path.getsize(hwh)},
            "build_dict_sha256": fsha(os.path.join(BUILD, "build.tcl.dict")),
            "sources_sha256_file": fsha(os.path.join(BUILD, "sources.sha256")),
            "timing": {"wns_ns": float(d["wns"]), "whs_ns": float(d["whs"]), "drc_errors": int(d["drc_errors"]),
                       "fails_at_mhz": {"66.67": -0.107, "71.43": -0.563, "76.92": -1.153}},
            "utilisation": util,
            "sim_evidence": ["v2/verify/h2t/RESULTS_H2T6.md (board-level SIM through the PL wrapper: C08 CRC "
                             "380d3327, 261,089 cycles, H2 and H2T equal per word; IRQ self-test PASS)",
                             "v2/verify/h2t/RESULTS_H2T5.md (SoC regression, formal, FPGA timing table)"],
            "board_run": {
                "status": "PASS (2026-12-19, BOARD_MEASURED, fclk0 62.5 MHz, PL ID 0xF2B00100, PARAMS 0x90083128; "
                          "board clock unsynchronised, so receipt stamps of runs 2-4 read 2026-09-30)",
                "runs": [
                    {"name": "run 1, H2T62_speech_test", "by": "owner, v2/verify/h2t/board_run_h2t.ps1",
                     "result": "12,000 windows, 6/6 segments hw_crc = host_crc; PC verify_receipts.py PASS, "
                               "0 class / 0 logit mismatches; cycles_per_hop_median 74,883"},
                    {"name": "run 2, C08 (H2T62_c08)", "by": "Claude via the owner's Jupyter login",
                     "result": "hw_crc 380d3327, 144 words = H2T-6 SIM; PC verify PASS 12/12. hw_cycles 951,687 "
                               "vs SIM 261,089: host-paced input, not comparable"},
                    {"name": "run 3, IRQ self-test", "by": "Claude, v2/verify/h2t/board_irq_host.py",
                     "result": "word 0x600D0007, CRC 448ff8b0, halt_cause 9 (EBREAK) = SIM; hw_cycles 11,123 vs "
                               "SIM 1,236 (waits for the host input word)"},
                    {"name": "run 4, 30-minute stress (H2T62_speech_test, --repeat=1000 --max-seconds=1800)",
                     "by": "Claude via the owner's Jupyter login",
                     "result": "1,398,000 windows (12,000 distinct), 699/699 segments, 0 class / 0 logit "
                               "mismatches (PC verify_receipts.py PASS); receipts outside Git, bound by sha256 "
                               "in the EXTERNAL.txt"},
                ],
                "receipts_sha256": {
                    "run1": "912b9b1839b2b8b538720ed745e9b44b49179b7f3b6ab811ab69b09e76a71422",
                    "c08": "3364adf59820312a741b4c05fe74f1c1100c95671a65d38cf44cf7f66852a804",
                    "irq": "07029a0a29d7ee93e66625bf59e68153154282f93cf7fc605516d0dc171532a2",
                    "stress": "4324518d820057aee1a9e359c579582eed7df7225a2efbc5b64e46339f81e389"},
                "evidence": "bound_files.board_evidence",
                "not_done": "restoring the 1.0 demo overlay after these runs was not done or verified (the board "
                            "was left on H2T); the PL configuration is volatile, so a power cycle also clears it",
            },
        },
        "recovery": "as fv2-pynq-k4_75: CTRL=2 in session; restore the 1.0 demo overlay (commit 14f0b9d); the PL "
                    "configuration is volatile",
        "scope_limits": [
            "no board throughput claim: the Python host paces the input (board cycle counts are not SoC cycles)",
            "62.5 MHz: the 16-entry PMP match limits Fmax; pipelining it would break cycle identity with H2",
            "certificate mode is not in this build (SEQ_CERT 0), as in fv2-pynq-k4_75",
        ],
        "bound_files": {role: {p: blob_sha(commit, p) for p in ps} for role, ps in BOUND.items()},
        "bitstream_sources": src,
    }
    return m


def check(m):
    errs = []
    c = m["hardware_commit"]
    for role, d in m["bound_files"].items():
        for p, h in d.items():
            if blob_sha(c, p) != h:
                errs.append(f"{role}: {p} differs at {c[:12]}")
    for p, v in m["bitstream_sources"].items():
        for cc in (c, m["bitstream_build_commit"]):
            if blob_sha(cc, p) != v["git_blob_sha256"]:
                errs.append(f"bitstream source {p} differs at {cc[:12]}")
    for _, _, path in build_sources():
        if path not in m["bitstream_sources"]:
            errs.append(f"build source {path} not bound")
    for key in ("bitstream", "hwh"):
        p = os.path.join(REPO, m["board"][key]["file"].split(" ")[0])
        if not os.path.exists(p):
            errs.append(f"{key} missing locally (cannot check)")
        elif fsha(p) != m["board"][key]["sha256"] or os.path.getsize(p) != m["board"][key]["bytes"]:
            errs.append(f"{key} differs from the manifest")
    return errs


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "write":
        m = make()
        errs = check(m)
        if errs:
            raise SystemExit("\n".join(errs))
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
              f"OK {m['id']} commit {m['hardware_commit'][:12]}: {n} files, bit/hwh; status {m['status']}, "
              f"approved={m['owner_approval']['approved']}, board_run {m['board']['board_run']['status'][:7]}")
        sys.exit(1 if errs else 0)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
