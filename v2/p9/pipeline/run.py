"""Pipelined core: python -B v2/p9/pipeline/run.py    one receipt.
Before, in any order (their results are part of the receipt):
  python -B v2/p9/regress.py pipeline                                       the H2T suites, 25 minutes
  formal/run.sh <v2> ~/fv2_p9/plf_insn insn 4 1200; the same with csr; formal/mutants.sh <v2> ~/fv2_p9/plf_mut      in WSL, 60 minutes
  two checks run into that limit; for them:  formal/run.sh <v2> ~/fv2_p9/plf_pc pc 1 1200 "" pc_fwd_ch0           with helper assertions, 13 minutes
      formal/hard.sh ~/fv2_p9/plf_hard 7200 reg_ch0=<its folder in checks/> broken_old_x_value=<the same of that broken copy>, 13 minutes
  python -B v2/p9/on_variant.py h2t suites.py fw verilator [g1_flat | g1_gap]        scalar firmware on H2T, H2T_STAGE=p9h2t, 6 minutes"""
import csv
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import common  # noqa: E402
import g10  # noqa: E402

V2, HOME = common.V2, "/home/anton/fv2_p9"
UNC, RUNS = Path("//wsl.localhost/Ubuntu-D" + HOME), common.V2 / "evidence/runs"
src, W = UNC / "pipeline_src", UNC / "pipeline_run"
shutil.rmtree(src, ignore_errors=True)
common.verilator_copy(common.h2t_sources(), src / "h2t")
common.verilator_copy(common.h2t_sources(HERE / "rtl"), src / "pipeline")
p = common.wsl(HERE / "all.sh", common.wslpath(V2), HOME + "/pipeline_src", HOME + "/pipeline_run", timeout=1800)
if "ALL_DONE" not in p.stdout:
    sys.exit(p.stdout[-3000:] + p.stderr[-3000:])


def load(name):
    return json.loads((W / name).read_text())


HARD = {v["name"]: v for v in map(json.loads, (UNC / "plf_hard/result.txt").read_text().splitlines())}


def formal(mode, count):
    d = UNC / f"plf_{mode}/cores/pipeline"
    rows = dict(re.findall(r"^(\S+)\.sby .*DONE \((\w+)", (d / "results.txt").read_text(), re.M))
    # checks that hit the 1200 s limit of run.sh: formal/hard.sh on the same netlist ("none": stopped without an answer)
    hard = {k: v for k, v in HARD.items() if k not in rows and v["answer"] != "none" and v["netlist"] == common.sha(d / "fv2_cpu_tap_flat.v")}
    rows |= {k: "PASS" if v["answer"] == "UNSAT" else "FAIL" for k, v in hard.items()}
    folders = [d]
    if mode == "csr" and "pc_fwd_ch0" not in rows:               # the same check with helper assertions, prepare.py mode pc
        folders.append(UNC / "plf_pc/cores/pipeline")
        rows["pc_fwd_ch0"] = re.search(r"^pc_fwd_ch0\.sby .*DONE \((\w+)", (folders[1] / "results.txt").read_text(), re.M)[1]
    # the checked copies = the core of this folder with outputs added; only the line of the next pc is written differently in mode pc
    lines = [v for v in (HERE / "rtl/fault_v_cpu.sv").read_text().splitlines() if v.strip() and not v.startswith(("module", "endmodule", ");")) and not v.endswith("retire_rd_addr")]
    same = all(v in f.read_text() for f in [k / "fault_v_cpu_tap.sv" for k in folders] for v in lines)
    return {"checks": rows, "count": len(rows), "expected": count, "solved_with_cadical": hard, "with_helper_assertions": ["pc_fwd_ch0"] if folders[1:] else [],
            "copy_has_every_line_of_the_core": same, "pass": len(rows) == count and set(rows.values()) == {"PASS"} and same}


def firmware(item):
    """Cycles of the scalar G10 firmware (B1/B3 code) from the newest receipts."""
    out = {}
    for r in sorted(RUNS.glob(f"p9{item}_fw_*")):
        meta = json.loads((r / "meta.json").read_text())
        args = meta["command"][-1]
        for f in r.glob("result_*.json"):
            v = json.loads(f.read_text())
            out[f"{args if args.startswith('g1') else 'three windows'} {f.stem[7:]}"] = {"cycles": v["total_cycles"], "retired": v["retired"], "got": v["got"], "verdict": v["verdict"], "receipt": r.name}
    return out


def legacy(receipt):
    """The suite ends at a table of cycle numbers. Compared here: everything else in that table (372 programs, two modes)."""
    changed, cpu_rows = set(), 0
    for n in (0, 1):
        new, old = (list(csv.DictReader(open(d / f"stream_mode{n}.csv"))) for d in (RUNS / receipt / "final/design/logs", V2 / "evidence/g4/regress_zmmul_p"))
        assert len(new) == len(old) == 372
        for a, b in zip(new, old):
            alone = int(b["dma_transactions"]) + int(b["acc_transactions"]) == 0
            cpu_rows += alone                                   # the others poll until the DMA or the accelerator is done
            changed |= {k for k in a if a[k] != b[k] and (alone or k != "retired")}
    return {"rows where only the CPU works": cpu_rows, "columns that differ": sorted(changed), "pass": changed <= {"cycles", "cpu_overlap", "concurrent_cycles", "cpu_useful"}}


regress = json.loads((HERE / "work_regress.json").read_text())
FIXED_CYCLES = {"core": "test_custom_latency and test_run_latency expect H2T's cycle numbers; the other 9 tests pass",
                "core3": "test_latency expects H2T's cycle number for a division; the other 10 tests pass", "legacy": "compares a table of cycle numbers, see legacy_without_cycles"}
fw = {k: firmware(k) for k in ("h2t", "pipeline")}
scalar = {k: {"h2t": a["cycles"], "pipeline": fw["pipeline"][k]["cycles"], "cycles_per_instruction": [round(v["cycles"] / v["retired"], 2) for v in (a, fw["pipeline"][k])],
              "speedup": round(a["cycles"] / fw["pipeline"][k]["cycles"], 3), "receipts": [a["receipt"], fw["pipeline"][k]["receipt"]],
              "pass": a["got"] == fw["pipeline"][k]["got"] and a["retired"] == fw["pipeline"][k]["retired"] and a["verdict"] == fw["pipeline"][k]["verdict"] == "PASS"}
          for k, a in fw["h2t"].items() if k in fw["pipeline"]}
synth = {t: {v["core"]: v for v in map(json.loads, (W / f"synth{t}.txt").read_text().splitlines())} for t in (40, 12, 8)}
engine = g10.main(W / "g10", ["B6", "B7", "B8", "B9", "B10"])
mutants = [json.loads(v) for v in (UNC / "plf_mut/result.txt").read_text().splitlines() if v.startswith("{")]
res = dict(random=load("random.json"), model_on_h2t=load("h2t.json"), broken_copies=load("mut/mutants.json"),
           formal_instructions=formal("insn", 48), formal_csr_traps_pc=formal("csr", 33), formal_broken_copies={"copies": mutants, "with cadical": {k: v for k, v in HARD.items() if k.startswith("broken")}, "pass": len(mutants) == 6 and all(v["pass"] for v in mutants) 
                                 and [v["answer"] for k, v in HARD.items() if k.startswith("broken")] == ["SAT"] * 2},
           h2t_suites={"suites": regress, "not_passed": {k: FIXED_CYCLES.get(k, "unexpected") for k, v in regress.items() if not v["pass"]},
                       "soc and cert": "values and their order compared, without the cycle column", "legacy_without_cycles": legacy(regress["legacy"]["receipt"]),
                       "criterion": "isa, arch and arch_split give the results of H2T", "pass": len(regress) == 16 and all(v["pass"] or k in FIXED_CYCLES for k, v in regress.items()) and legacy(regress["legacy"]["receipt"])["pass"]
                       and "failures=2" in str(regress["core"]["tail"]) and "failures=1" in str(regress["core3"]["tail"])},
           g10_engine_configurations=engine | {"pass": all(v["pass"] for v in engine.values())}, g10_scalar_firmware=scalar | {"pass": len(scalar) == 8 and all(v["pass"] for v in scalar.values())},
           synthesis={f"target_{t}_ns": v | {"added_area": v["pipeline"]["area_um2"] / v["h2t"]["area_um2"] - 1, "longest_path_ns": {k: round(t - c["slack_ns"], 2) for k, c in v.items()}} for t, v in synth.items()}
           | {"note": "ABC crashes on the pipelined core with the first steps used for the other P9 items, so both cores are built here with strash; dch -f", "pass": all(c["slack_ns"] > 0 for v in synth.values() for c in v.values())})
inputs = [*(f for d in (HERE, HERE / "rtl", HERE / "formal", HERE.parent / "cosim", HERE.parent) for f in d.iterdir() if f.is_file() and f.suffix != ".json"), *common.h2t_sources()]
root = common.receipt("pipeline", inputs, "SIM, BMC and SYNTH")
for f in ("random.json", "h2t.json", "synth40.txt", "synth12.txt", "synth8.txt", "mutants.txt"):
    shutil.copy(W / f, root / f)
for mode in ("insn", "csr"):
    shutil.copy(UNC / f"plf_{mode}/cores/pipeline/results.txt", root / f"formal_{mode}.txt")
shutil.copy(UNC / "plf_hard/result.txt", root / "formal_hard.txt")
shutil.copy(UNC / "plf_pc/cores/pipeline/results.txt", root / "formal_pc.txt")
ok = common.finish(root, res)
print(json.dumps({k: v.get("pass") for k, v in res.items() if isinstance(v, dict)}, indent=1))
sys.exit(not ok)
