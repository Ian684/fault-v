"""Independent audit of the ecosystem's extension of LAB04 (its ADR 0057): the three modes of the 1.0 chip (B0, B1, B2) on
the same ECG cells and patients, and the board runs of all six cores. No gate depends on it.

  python -I extension.py pilot <ecosystem repository> <commit> <output.json>               tune fold only
  python -I extension.py simulation <ecosystem repository> <commit> <run id> <output.json>
  python -I extension.py board <ecosystem repository> <commit> <run id> <output.json>

Trace reader, references, B10 records and statistics are those of audit.py. The last two forms need the owner's approval of
the LAB04 registration, and an extension contract that was committed before the run started and never changed.
"""
import calendar
import io
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit as a  # noqa: E402

CONTRACT = "contracts/lab04_extension.json"
OWN_CORES, OWN_PRIMARY = ("B0", "B1", "B2"), ("B2", "ecg5_flat", 32)
LEVELS = ("1,1,1", "0,0,0", "0,1,1", "1,0,1", "1,1,0", "8,8,8", "16,16,16", "32,32,32")     # ADR-0028 section 2.5, in this order
ALL_CORES = OWN_CORES + a.CORES
a.END.update({core: "cause=9" for core in OWN_CORES})             # the 1.0 chip ends with the same instruction as B3


def cell(model, hop):
    return f"{model}_{hop}"


def folder_files(repo, folder):
    """All files of an evidence folder, also those in subfolders, checked against its receipt."""
    names = repo.git("ls-tree", "-r", "--name-only", f"{repo.commit}:{folder}").decode().split()
    files = {n: repo.read(f"{folder}/{n}") for n in names if n != "receipt.json"}
    receipt = json.loads(repo.read(f"{folder}/receipt.json"))
    a.need(receipt["files"] == {n: a.sha(d) for n, d in files.items()}, f"{folder}: files differ from the receipt")
    a.need(receipt["run_id"] == folder.split("/")[-1], f"{folder}: run id")
    return receipt, files


def started(name):
    return calendar.timegm(time.strptime(re.search(r"\d{8}T\d{6}Z", name)[0], "%Y%m%dT%H%M%SZ"))


def contract(repo):
    """The extension, the LAB04 registration under it, and the time at which the extension was committed."""
    reg, digest = a.registration(repo)
    a.approval(repo, digest)
    raw = repo.read(CONTRACT)
    ext = json.loads(raw)
    a.need(ext["lab04_registration_sha256"] == digest, "the extension names another registration")
    a.need(tuple(ext["cores"]) == OWN_CORES and tuple(ext["primary"]) == OWN_PRIMARY, "cores or primary comparison of the extension")
    a.need(set(ext["b2_thresholds"]) == {cell(m, h) for m, h, _ in a.CELLS} and set(ext["b2_thresholds"].values()) <= set(LEVELS), "thresholds")
    changed = [p for p, pin in ext["locked_files"].items() if a.sha(repo.read(p)) != pin]
    a.need(not changed, f"changed after the extension was registered: {changed}")
    commits = repo.git("log", "--format=%H %ct", repo.commit, "--", CONTRACT).decode().split()
    a.need(len(commits) == 2, "the extension was changed after its first commit")
    return ext, reg, a.sha(raw), int(commits[1])


def complete(log):
    """The shell writes no DONE line; audit.py asks for one. A run without an end has a TIMEOUT line and gets none."""
    lines = log.splitlines()
    if "DONE" not in lines and "TIMEOUT" not in lines and lines and lines[-1].startswith("STACK "):
        lines.insert(-1, "DONE")
    return "\n".join(lines) + "\n"


def events(log):
    """What two runs of one program must have in common: every write with its clock cycle, the end and the stack."""
    rows = [line.split() for line in log.splitlines()]
    a.need(rows and not any(r[0] == "TIMEOUT" for r in rows), "no complete run")
    return [(int(r[1]), int(r[3], 16)) for r in rows if r[0] == "PORT"], [r[1:3] for r in rows if r[0] in ("HALT", "STACK")]


def equal(log, other):
    try:
        return events(log) == events(other)
    except a.Wrong:
        return False


# ----- the three commands
def pilot(repo, out):
    """The pilot on the tune fold: the choice of the B2 thresholds, exact words, and the same trace as the chip's testbench."""
    ext, reg, digest, _ = contract(repo)
    receipt, files = folder_files(repo, "evidence/" + ext["pilot"])
    a.need(receipt["part"] == "pilot" and receipt["exit"] == 0, "the pilot did not end")
    logs, jobs = {k: complete(v) for k, v in a.unpack(files["traces.tar.gz"]).items()}, []
    for m, hop, hops in a.CELLS:
        n = hop * hops
        streams = dict(noise=np.random.default_rng(20261222).integers(-128, 128, n, dtype=np.int8),
                       tune=np.load(a.DATA / "tune" / f"{m}.npy", allow_pickle=False)[:n])
        jobs += [((m, hop, kind), (m, hop, hops, x)) for kind, x in streams.items()]
    want, hops, choice = a.references(jobs), 0, {}
    for m, hop, _ in a.CELLS:
        speed = [a.middle(a.cycles("B2", logs[f"B2_{cell(m, hop)}_tune_{t.replace(',', '-')}"], want[m, hop, "tune"])[a.STATISTICS["warmup"]:])
                 for t in LEVELS]
        choice[cell(m, hop)] = LEVELS[speed.index(min(speed))]
        for core in OWN_CORES:
            for kind in ("noise", "tune"):
                hops += len(a.cycles(core, logs[f"{core}_{cell(m, hop)}_{kind}"], want[m, hop, kind]))
    a.need(choice == ext["b2_thresholds"], f"the fastest thresholds are {choice}")
    benches = [k for k in logs if k.startswith("bench_")]
    a.need(len(benches) == len(OWN_CORES) * len(a.CELLS) and all(equal(logs[k], logs[k.removeprefix("bench_")]) for k in benches),
           "the shell and the testbench of the 1.0 chip differ")
    save(out, dict(audit="LAB04 extension, pilot", evidence_class="SIM", ecosystem_commit=repo.commit, pilot=ext["pilot"], extension_sha256=digest,
                   b2_thresholds=choice, exact_hops=hops, same_as_the_testbench_of_the_chip=len(benches), test_fold_opened=False, verdict="PASS"))


def simulated(repo, name):
    """The 720 traces of the extension's run, and what the receipt says about them."""
    ext, reg, digest, committed = contract(repo)
    receipt, files = folder_files(repo, "evidence/" + name)
    a.need(receipt["part"] == "run" and receipt["evidence_level"] == "SIM" and receipt["extension_sha256"] == digest, "another run or another contract")
    a.need(committed <= started(name), "the run started before the extension was committed")
    logs, status = {k: complete(v) for k, v in a.unpack(files["traces.tar.gz"]).items()}, json.loads(files["runs.json"])
    keys = {f"{c}_{cell(m, h)}_{u}" for c in ALL_CORES for m, h, _ in a.CELLS for u in reg["units"]}
    a.need(set(logs) == set(status) == keys, "number of simulations")
    return ext, reg, digest, logs, status, json.loads(files["audit.json"])


def registered(repo, digest):
    """The traces of the one complete run of the LAB04 registration."""
    found = []
    for name in repo.names("evidence"):
        if name.startswith("lab04-registered-") and "receipt.json" in repo.names("evidence/" + name):
            receipt = json.loads(repo.read(f"evidence/{name}/receipt.json"))
            if receipt["exit"] == 0 and receipt["registration_sha256"] == digest:
                found.append(name)
    a.need(len(found) == 1, f"{len(found)} complete runs of the LAB04 registration")
    logs = a.unpack(a.archive(repo, "evidence/" + found[0])[1]["traces.tar.gz"])
    return found[0], {k: v for k, v in logs.items() if not k.endswith("_tune")}


def judge(reg, logs, status, want, b10):
    """The 12 comparisons of B0, B1 and B2 with B10, by the rules of audit.py."""
    keep = a.CORES, a.PRIMARY
    a.CORES, a.PRIMARY = OWN_CORES, OWN_PRIMARY
    try:
        keyed = {(c, m, h, u): logs[f"{c}_{cell(m, h)}_{u}"] for c in OWN_CORES for m, h, _ in a.CELLS for u in reg["units"]
                 if status[f"{c}_{cell(m, h)}_{u}"]["status"] == "OK"}
        return a.judge(reg["units"], keyed, want, b10)
    finally:
        a.CORES, a.PRIMARY = keep


def test_references(reg):
    manifest, jobs = json.loads(a.OWN.read(a.G10B + "/test_streams_manifest.json")), []
    for m, hop, hops in a.CELLS:
        for unit in reg["units"]:
            data = (a.DATA / "test" / m / f"{unit}.npy").read_bytes()
            a.need(a.sha(data) == manifest["files"][f"{m}/{unit}.npy"], f"{m} {unit}: other samples than B10 had")
            jobs.append(((m, hop, unit), (m, hop, hops, np.load(io.BytesIO(data), allow_pickle=False)[:hops * hop])))
    return a.references(jobs)


def simulation(repo, name, out):
    ext, reg, digest, logs, status, theirs = simulated(repo, name)
    base, old = registered(repo, ext["lab04_registration_sha256"])
    differ = sorted(k for k, log in old.items() if status[k]["status"] != "OK" or not equal(logs[k], log))
    a.need(len(old) == 360 and theirs["repeated_runs"] == 360 and theirs["repeated_runs_that_differ"] == differ, "list of the repeated runs that differ")
    result = judge(reg, logs, status, test_references(reg), a.b10_records(reg["units"]))
    a.same(result["comparisons"], theirs)
    save(out, dict(audit="LAB04 extension, simulation", evidence_class="SIM", ecosystem_commit=repo.commit, run_id=name, extension_sha256=digest,
                   registered_run=base, runs_of_B3_to_B5_repeated=len(old), of_these_different=differ, agrees_with_the_other_side=True, **result))


def board(repo, name, out):
    receipt, files = folder_files(repo, "evidence/" + name)
    a.need(receipt["evidence_level"] == "BOARD_MEASURED", "not a board run")
    plan, plan_digest = json.loads(files["plan.json"]), a.sha(files["plan.json"])
    ext, reg, digest, logs, status, _ = simulated(repo, plan["simulated"])
    a.need(plan["extension_sha256"] == digest, "the plan names another contract")
    build = json.loads(repo.read(f"evidence/{plan['bitstreams']}/receipt.json"))
    seen, differ, writes, clocks = set(), {}, 0, {}
    for part in plan["builds"]:
        shell = part["bitstream"].removesuffix(".bit")
        a.need(plan["files"][part["bitstream"]] == build["shells"][shell]["bitstream_sha256"], f"{shell}: another bitstream than the build receipt")
        for config in part["configs"]:
            record = json.loads(files[f"board/{config}.json"])
            a.need(record["plan_sha256"] == plan_digest and record["bitstream_sha256"] == plan["files"][part["bitstream"]] and
                   record["host_sha256"] == ext["locked_files"]["tests/lab04_board/host.py"] and
                   record["traces_sha256"] == a.sha(files[f"board/{config}.traces.npz"]), f"{config}: the record does not belong to this plan")
            clocks[config] = record["clock_mhz"]
            planned = {r["key"]: r for r in plan["runs"][config]}
            a.need(set(planned) == set(record["runs"]) and all(r["memory_sha256"] == status[k]["memory_sha256"] for k, r in planned.items()),
                   f"{config}: other runs or images than simulated")
            seen |= set(planned)
            with np.load(io.BytesIO(files[f"board/{config}.traces.npz"]), allow_pickle=False) as traces:
                for key, row in record["runs"].items():
                    reason = row.get("error") or board_differs(row, traces[key], planned[key], logs[key])
                    if reason:
                        differ[key] = reason
                    else:
                        writes += len(traces[key])
    a.need(seen == set(logs), "the board did not get every simulated run")
    theirs = json.loads(files["audit.json"])
    a.need(set(theirs["runs_that_differ"]) == set(differ) and theirs["runs"] == len(seen), "list of the runs that differ")
    save(out, dict(audit="LAB04 extension, board", evidence_class="BOARD_MEASURED", ecosystem_commit=repo.commit, run_id=name, simulated_run=plan["simulated"],
                   extension_sha256=digest, runs=len(seen), equal_to_the_simulation=len(seen) - len(differ), different=differ, status_writes_equal=writes,
                   clock_mhz=clocks, verdict="PASS" if not differ else "FAIL"))


def board_differs(row, trace, planned, log):
    """None when the board wrote the simulated words in the simulated cycles and ended in the same way."""
    writes, ((end, _), (bss, stack)) = events(log)
    if row["overflow"] or not row["done"] or row["bad_access"]:
        return "the run did not end cleanly"
    if [(int(cycle), int(word)) for word, cycle in trace.tolist()] != writes:
        return "another word or another cycle"
    if (planned["bss_end"], row["stack_low"]) != (int(bss, 16), int(stack, 16)):
        return "another stack"
    kind, value = end.split("=")
    return None if int(value) == int(row[{"cause": "cause", "trap": "halted", "done": "done"}[kind]]) else "another end"


def save(out, result):
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf8", newline="\n")
    print({k: v for k, v in result.items() if k != "comparisons"})
    for r in result.get("comparisons", []):
        print(f"{r['base']} / B10 {r['model']} hop {r['hop']}: {r.get('median', 0):.3f} {r.get('ci95')} {r['n_ok']}/{r['n_units']} {r['verdict']}{' (primary)' * r['primary']}")


if __name__ == "__main__":
    command = dict(pilot=pilot, simulation=simulation, board=board).get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not command or len(sys.argv) != (5 if command is pilot else 6):
        raise SystemExit(__doc__)
    command(a.Repository(*sys.argv[2:4]), *sys.argv[4:-1], Path(sys.argv[-1]))
