"""G7 (E34): negative controls for the 2.0 SoC integration and the compiler. Each mutant must be detected.

  python run_mutants_g7.py            -> mutants_g7_result.json / .txt

Tests per mutant (the corresponding tests, same as for the unmutated design):
  T1 run_soc.py speech flat primary, real tune stream, hop 256, 6 hops (scratchpad + DMEM model, flat head), firmware
     -DBUSY_TOUCH (writes and reads back a DMEM probe while polling the busy sequencer)
  T2 run_soc.py fault9 GAP, FAST_GAP firmware, real stream, hop 128, 8 hops (CPU head, RELEASE, rolling sum); the
     sensor delivers one word per 301 cycles (SIN_GAP=300), so the firmware's input loads wait on an empty FIFO
  T3 test_fv2c.py (compiler acceptance/rejection + independent layout check) -- compiler mutants only
A test detects a mutant when its verdict is FAIL (oracle mismatch, sequencer error, timeout, halt) or, for T3,
when any case fails. The unmutated design must PASS every test (control runs, same settings).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
PY = sys.executable
SP = "../../models/speech_pilot/kws10_c/model_flat_s1.json"
SPS = r"E:\Codex\Fault_V2_Diamond\data\derived\speech_tune_stream.npy"
F9 = "../../models/cwru_pilot/fault9_v1/model_gap_s2.json"
F9S = "../../fpga/fw_v1/build/stream_gap.npy"
MUT = [  # name, kind (rtl swap target or tool), what it breaks
    ("g1_wport_collide", "soc/fv2_soc.sv", "engine write accepted while the A read uses the same bank (port-0 conflict)"),
    ("g2_scratch_offset", "soc/fv2_soc.sv", "engine A address into the scratchpad off by one word"),
    ("g3_legacy_during_engine", "soc/fv2_mem.sv", "CPU data access granted while the sequencer owns the memory"),
    ("g4_port1_bank", "soc/fv2_mem.sv", "engine B read data taken from the A bank select"),
    ("g5_stat_addr", "soc/fv2_mmio.sv", "status reads return the next status word"),
    ("g6_cmd_noblock", "soc/fv2_mmio.sv", "command store completes before the sequencer accepts it"),
    ("g7_pop_empty", "soc/fv2_mmio.sv", "input load pops the FIFO when it is empty"),
    ("g8_fv2c_no_tap_reverse", "tool", "compiler packs conv taps without the reversal (ADR-0009)"),
    ("g9_fv2c_ring_short", "tool", "compiler sizes rings 4 frames below Theorem R"),
    ("g10_fv2c_no_capacity", "tool", "compiler placement ignores the region end (64 words)"),
]


def soc(name, model, hop, stream, nh, extra):
    r = subprocess.run([PY, os.path.join(HERE, "run_soc.py"), name, model, str(hop), stream, str(nh)] + extra, cwd=HERE,
                       capture_output=True, text=True)
    res = os.path.join(HERE, f"work_{name}", "result.json")
    if r.returncode or not os.path.exists(res):
        msg = (r.stdout + r.stderr).strip()
        # an RTL that does not elaborate is not a detection (the mutant must be a valid design)
        if "xvlog:" in msg or "xelab:" in msg or ("Traceback" in msg and "AssertionError" not in msg):
            return dict(verdict="BUILD_ERROR", note=msg[-300:])
        return dict(verdict="FAIL", note=("compile/firmware: " + msg[-300:]))
    j = json.load(open(res))
    return dict(verdict=j["verdict"], hops_ok=j["hops_ok"], hops=j["hops_checked"], errors=j["errors"][:2],
                seq_errors=j["seq_errors"][:2], timeout=j["timeout"], halt=j["halt"][:1])


def tests(tag, extra, tool=None):
    out = dict(T1=soc(f"e34_{tag}_sp", SP, 256, SPS, 6, extra + ["--fw-flags=-DBUSY_TOUCH"]), T2=soc(f"e34_{tag}_f9", F9, 128, F9S, 8,
                                                                       extra + ["--fw-flags=-DFAST_GAP", "--rtl-params=SIN_GAP:300"]))
    if tool is not None:
        r = subprocess.run([PY, os.path.join(HERE, "test_fv2c.py")] + ([f"--tool={tool}"] if tool else []), cwd=HERE,
                           capture_output=True, text=True)
        out["T3"] = dict(verdict="PASS" if r.returncode == 0 else "FAIL", tail=r.stdout.strip().splitlines()[-1])
    return out


def main():
    rows = [dict(name="control", target="-", what="unmutated design", tests=tests("control", [], tool=""))]
    rows[0]["detected"] = any(t["verdict"] == "FAIL" for t in rows[0]["tests"].values())
    print("control", {k: v["verdict"] for k, v in rows[0]["tests"].items()}, flush=True)
    for name, target, what in MUT:
        if target == "tool":
            t = tests(name, [f"--tool=mutants/{name}.py"], tool=f"mutants/{name}.py")
        else:
            t = tests(name, [f"--swap={target}:mutants/{name}.sv"])
        det = [k for k, v in t.items() if v["verdict"] == "FAIL"]
        rows.append(dict(name=name, target=target, what=what, tests=t, detected=bool(det), detected_by=det))
        print(name, "detected" if det else "NOT DETECTED", det, flush=True)
    summ = dict(control_pass=not rows[0]["detected"], mutants=len(MUT), detected=sum(r["detected"] for r in rows[1:]),
                build_errors=sum(any(v["verdict"] == "BUILD_ERROR" for v in r["tests"].values()) for r in rows))
    json.dump(dict(summary=summ, rows=rows), open(os.path.join(HERE, "mutants_g7_result.json"), "w"), indent=1)
    with open(os.path.join(HERE, "mutants_g7_result.txt"), "w") as f:
        for r in rows:
            f.write(f"{r['name']} detected={r['detected']} :: " +
                    " | ".join(f"{k}:{v['verdict']}" for k, v in r["tests"].items()) + "\n")
        f.write(json.dumps(summ) + "\n")
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
