"""Independent audit of LAB04: three standard RISC-V cores (B3, B4, B5) against B10 on the 30 ECG patients of G10b.

The ecosystem project registered the comparison (its ADR 0052) and runs the simulations. This program judges the archived
traces with this project's own parts: the oracle of v2/reference, the raw B10 records of G10b, and the statistics of
ADR-0024 section 6 written out again below. It imports nothing of the ecosystem's code and reads its repository through
git objects only.

  python -I audit.py pilot <ecosystem repository> <commit> <output.json>             tune fold and noise only
  python -I audit.py run <ecosystem repository> <commit> <run id> <output.json>      needs the owner's approval

The second form is the only one that opens the test fold, and only when the commit holds an approval of exactly the
registration that the run names.
"""
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np

V2 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V2 / "reference"))
from oracle import Oracle  # noqa: E402

DATA = V2.parents[1] / "data/derived/g10b"
G10B = "v2/evidence/runs/g10b_frozen_20261221T015517Z_2f2a079"
MODELS = {"ecg5_flat": "v2/models/ptbxl/ecg5/model_flat_s1.json", "ecg5_gap": "v2/models/ptbxl/ecg5/model_gap_s2.json"}
# What this side expects to be registered. The numbers of the statistics are those of ADR-0024 section 6.
CORES = ("B3", "B4", "B5")
CELLS = (("ecg5_flat", 32, 71), ("ecg5_flat", 64, 45), ("ecg5_gap", 32, 156), ("ecg5_gap", 64, 78))
PRIMARY = ("B5", "ecg5_flat", 32)
STATISTICS = dict(warmup=3, draws=2000, seed=20261203, min_units=30, min_effect=0.05)
END = {"B3": "cause=9", "B4": "trap=1", "B5": "done=1"}       # how a program ends that ran to its last line
RAM_END = 0x10004000


class Wrong(Exception):
    pass


def need(ok, message):
    if not ok:
        raise Wrong(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Repository:
    """One commit of a repository, read only."""

    def __init__(self, folder, commit):
        self.folder = folder
        self.commit = self.git("rev-parse", "--verify", commit + "^{commit}").decode().strip()

    def git(self, *args):
        return subprocess.run(["git", "-C", self.folder, *args], check=True, capture_output=True).stdout

    def read(self, path):
        return self.git("show", f"{self.commit}:{path}")

    def names(self, folder):
        return self.git("ls-tree", "--name-only", f"{self.commit}:{folder}").decode().split()


# ----- our own inputs
OWN = Repository(V2.parent, "HEAD")         # committed files as git holds them, whatever the line ends of the checkout


def model(name):
    return json.loads(OWN.read(MODELS[name]))


def reference(job):
    """Every word a correct program writes for one stream: per hop its two marks, the logits, the class, the end mark."""
    name, hop, hops, x = job
    oracle, x, rows = Oracle(model(name)), x.astype(np.int64), []
    for n in range(hops):
        out = oracle.window(x, (n + 1) * hop - 1)
        rows.append((out["cls"], [w & 0xffffffff for w in (0xf3000000 | n, 0xf2000000 | n, *out["logits"], out["cls"], 0xf4000000 | n)]))
    return rows


def references(jobs, processes=8):
    with Pool(processes) as pool:
        return dict(zip([j[0] for j in jobs], pool.map(reference, [j[1] for j in jobs], chunksize=1)))


def b10_records(units):
    """The raw B10 records of G10b, each against the hash list that was committed with the frozen run."""
    pins = dict(reversed(line.split(" *")) for line in OWN.read(G10B + "/raw_cells.sha256").decode().splitlines())
    records = {}
    for name, hop, _ in CELLS:
        for unit in units:
            file = f"B10_{name}_{hop}_{unit}.json"
            data = (DATA / "frozen/runs" / file).read_bytes()
            need(sha(data) == pins[file], f"{file}: not the frozen record")
            records[name, hop, unit] = json.loads(data)
    return records


# ----- one trace
def cycles(core, log, want):
    """Clock cycles of every hop, from its first mark to the write of the class. Any difference to `want` is an error."""
    lines = log.splitlines()
    kinds = [line.split(" ", 1)[0] for line in lines]
    need(kinds == ["PORT"] * (len(kinds) - 3) + ["HALT", "DONE", "STACK"], "the log does not end as a complete run does")
    halt = lines[-3].split()
    need(halt[1] == END[core] and halt[2] == "status=1" and (core == "B3" or halt[-1] == "bad_access=0"), "bad end: " + lines[-3])
    data_end, lowest = (int(v, 16) for v in lines[-1].split()[1:])
    need(data_end < lowest < RAM_END, "the stack reached the data")
    port = [re.fullmatch(r"PORT (\d+) (\d+) ([0-9a-f]{8})", line) for line in lines[:-3]]
    need(all(port), "a line that is not a port write")
    clock, time, word = ([int(p[1]) for p in port], [int(p[2]) for p in port], [int(p[3], 16) for p in port])
    need(word == [w for _, frame in want for w in frame] + [1], "other words than the reference")
    need(all(b > a for a, b in zip(clock, clock[1:])), "the clock count does not rise")
    need(len({t - 10 * c for t, c in zip(time, clock)}) == 1, "clock count and simulated time (10 ns per clock) disagree")
    need(int(halt[3].split("=")[1]) >= clock[-1], "the run ended before its last write")
    size = len(want[0][1])
    return [clock[i + size - 2] - clock[i] for i in range(0, size * len(want), size)]


# ----- statistics of ADR-0024 section 6
def middle(values):
    v, n = sorted(values), len(values)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def quantile(values, q):
    v, at = sorted(values), q * (len(values) - 1)
    low = int(at)
    return v[low] if low == at else v[low] + (at - low) * (v[low + 1] - v[low])


def verdict(units, ok, median, interval):
    if units < STATISTICS["min_units"]:
        return "LIMITED"
    if ok < units:
        return "INCOMPLETE"
    if median >= 1 + STATISTICS["min_effect"] and interval[0] > 1:
        return "CANDIDATE_FASTER"
    if median <= 1 / (1 + STATISTICS["min_effect"]) and interval[1] < 1:
        return "BASELINE_FASTER"
    return "NO_CLAIM"


def compare(units, base, b10, hops):
    """base: {unit: cycles, or None after a failure}; b10: {unit: cycles}. A failed unit stays in the denominator."""
    warm = slice(STATISTICS["warmup"], hops)
    medians = {u: [middle(base[u][warm]), middle(b10[u][warm])] for u in units if base[u] is not None}
    ratios = [a / b for a, b in medians.values()]
    out = dict(n_units=len(units), n_ok=len(ratios), failed_or_missing=[u for u in units if base[u] is None], cycles=medians)
    if ratios:
        picks = np.random.default_rng(STATISTICS["seed"]).integers(0, len(ratios), size=(STATISTICS["draws"], len(ratios)))
        draws = [middle([ratios[i] for i in row]) for row in picks.tolist()]
        out.update(median=middle(ratios), ci95=[quantile(draws, .025), quantile(draws, .975)], ratio_min=min(ratios), ratio_max=max(ratios))
        if len(ratios) == 30:                                     # a second interval without any random draw
            out["order_statistic_interval_957"] = [sorted(ratios)[9], sorted(ratios)[20]]
    out["verdict"] = verdict(len(units), len(ratios), out.get("median"), out.get("ci95"))
    return out


def judge(units, logs, want, b10):
    """All 12 comparisons from the traces. logs: {(core, model, hop, unit): text}; want: {(model, hop, unit): reference}."""
    rows, exact = [], 0
    for name, hop, hops in CELLS:
        mine = {}
        for unit in units:
            r = b10[name, hop, unit]
            need(r["status"] == "OK" and r["exact"] is True and not r["errors"] and len(r["l2"]) == 5000 // hop, f"B10 {name} {hop} {unit}")
            need(r["cls"][:hops] == [c for c, _ in want[name, hop, unit]], f"B10 {name} {hop} {unit}: class differs from the oracle")
            mine[unit] = r["l2"]
        for core in CORES:
            base, reasons = {}, {}
            for unit in units:
                try:
                    need((core, name, hop, unit) in logs, "no trace")
                    base[unit] = cycles(core, logs[core, name, hop, unit], want[name, hop, unit])
                    exact += hops
                except Wrong as error:
                    base[unit], reasons[unit] = None, str(error)
            rows.append(dict(base=core, candidate="B10", model=name, hop=hop, hops=hops, primary=(core, name, hop) == PRIMARY,
                             **compare(units, base, mine, hops), reasons=reasons))
    return dict(comparisons=rows, exact_hops=exact, complete=all(r["n_ok"] == r["n_units"] for r in rows))


def same(mine, theirs):
    """The other side's published table against ours: names, counts, medians per patient, ratio, interval, verdict."""
    need(len(mine) == len(theirs["comparisons"]) == len(CELLS) * len(CORES), "number of comparisons")
    for a, b in zip(mine, theirs["comparisons"]):
        where = f"{a['base']} {a['model']} {a['hop']}: "
        for key in ("base", "candidate", "model", "hop", "hops", "primary", "n_units", "n_ok", "failed_or_missing", "verdict"):
            need(a[key] == b[key], f"{where}{key} {a[key]} here, {b[key]} there")
        need(a["cycles"].keys() == b["cycles"].keys() and
             all(np.array_equal(a["cycles"][u], b["cycles"][u]) for u in a["cycles"]), where + "medians per patient")
        if a["n_ok"]:
            need(np.allclose([a["median"], *a["ci95"]], [b["median"], *b["ci95"]], rtol=1e-12, atol=0), where + "ratio or interval")


# ----- the two commands
def unpack(data):
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name.removesuffix(".log"): tar.extractfile(m).read().decode() for m in tar}


def archive(repo, folder):
    """All files of one evidence folder, checked against its receipt."""
    receipt = json.loads(repo.read(f"{folder}/receipt.json"))
    files = {n: repo.read(f"{folder}/{n}") for n in repo.names(folder) if n != "receipt.json"}
    need(receipt["files"] == {n: sha(d) for n, d in files.items()}, "files differ from the receipt")
    need(receipt["run_id"] == folder.split("/")[-1] and receipt["evidence_level"] == "SIM", "receipt")
    return receipt, files


def registration(repo):
    """The registered contract, compared with what this side expects."""
    raw = repo.read("contracts/lab04_registration.json")
    reg = json.loads(raw)
    need([tuple(c) for c in reg["cells"]] == list(CELLS) and tuple(reg["cores"]) == CORES and tuple(reg["primary"]) == PRIMARY, "cells")
    need(reg["candidate"] == "B10" and reg["statistics"] == STATISTICS and reg["board"] == "NOT_RUN", "rules")
    need(reg["models"] == {m: sha(OWN.read(p)) for m, p in MODELS.items()}, "models")
    manifest = OWN.read(G10B + "/test_streams_manifest.json")
    need(reg["units"] == json.loads(manifest)["units"] and reg["units_manifest"]["sha256"] == sha(manifest), "patients")
    need(reg["b10_hashes"]["sha256"] == sha(OWN.read(G10B + "/raw_cells.sha256")), "list of the B10 records")
    changed = [p for p, digest in reg["locked_files"].items() if sha(repo.read(p)) != digest]
    need(not changed, f"changed after the registration: {changed}")
    return reg, sha(raw)


def approval(repo, digest):
    found = []
    for name in repo.names("evidence"):
        if name.startswith("owner-approval-") and name.endswith("-lab04-registration"):
            receipt = json.loads(repo.read(f"evidence/{name}/receipt.json"))
            if receipt["exit"] == 0 and receipt["approves_registration_sha256"] == digest:
                found.append(name)
    need(len(found) == 1, "the owner has not approved this registration")
    return found[0]


def pilot(repo, out):
    """Our reader, oracle and medians on the pilot's 48 traces. This shows that both sides read the traces the same way."""
    reg, digest = registration(repo)
    receipt, files = archive(repo, "evidence/" + reg["pilot"])
    logs, theirs = unpack(files["traces.tar.gz"]), json.loads(files["audit.json"])
    jobs = []
    for c in receipt["cells"]:
        n = c["hops"] * c["hop"]
        streams = dict(noise=np.random.default_rng(20261222).integers(-128, 128, n, dtype=np.int8),
                       tune=np.load(DATA / "tune" / f"{c['model']}.npy", allow_pickle=False)[:n])
        jobs += [((c["model"], c["hop"], kind), (c["model"], c["hop"], c["hops"], x)) for kind, x in streams.items()]
    want, hops = references(jobs), 0
    need(len(logs) == len(theirs["runs"]) == 48, "number of traces")
    for r in theirs["runs"]:
        key = r["model"], r["hop"], r["stream"]
        mine = cycles(r["core"], logs["{}_{}_{}_{}".format(r["core"], *key)], want[key])
        need([middle(mine[3:]), min(mine[3:]), max(mine[3:]), mine[:3]] == [r["l2_median"], r["l2_min"], r["l2_max"], r["cold"]], f"{r['core']} {key}: cycles")
        hops += len(mine)
    need(hops == theirs["exact_hops"], "number of exact hops")
    result = dict(audit="LAB04 pilot", ecosystem_commit=repo.commit, pilot=reg["pilot"], registration_sha256=digest, traces=len(logs),
                  exact_hops=hops, test_fold_opened=False, verdict="PASS")
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf8", newline="\n")
    print(result)


def run(repo, name, out):
    reg, digest = registration(repo)
    owner = approval(repo, digest)
    receipt, files = archive(repo, "evidence/" + name)
    need(receipt["registration_sha256"] == digest and receipt["owner_approval"] == owner, "the run used another registration")
    logs = unpack(files["traces.tar.gz"])
    status = json.loads(files["runs.json"])
    tune = {k: logs.pop(k) for k in list(logs) if k.endswith("_tune")}
    _, before = archive(repo, "evidence/" + reg["pilot"])
    before = unpack(before["traces.tar.gz"])
    need(len(tune) == len(CELLS) * len(CORES) and all(before[k] == v for k, v in tune.items()), "the gate traces differ from the pilot's")
    need(set(status) == set(logs) | set(tune) and len(logs) == len(CELLS) * len(CORES) * len(reg["units"]), "number of simulations")
    # From here on the test fold: the same files that B10 read, by hash.
    manifest, jobs = json.loads(OWN.read(G10B + "/test_streams_manifest.json")), []
    for m, hop, hops in CELLS:
        for unit in reg["units"]:
            data = (DATA / "test" / m / f"{unit}.npy").read_bytes()
            need(sha(data) == manifest["files"][f"{m}/{unit}.npy"], f"{m} {unit}: other samples than B10 had")
            jobs.append(((m, hop, unit), (m, hop, hops, np.load(io.BytesIO(data), allow_pickle=False)[:hops * hop])))
    keyed = {(*re.fullmatch(r"(B\d)_(ecg5_\w+)_(\d+)_(\d+)", k).groups(),): v for k, v in logs.items()}
    keyed = {(c, m, int(h), u): v for (c, m, h, u), v in keyed.items() if status[f"{c}_{m}_{h}_{u}"]["status"] == "OK"}
    result = judge(reg["units"], keyed, references(jobs), b10_records(reg["units"]))
    same(result["comparisons"], json.loads(files["audit.json"]))
    result = dict(audit="LAB04 registered run", evidence_class="SIM", ecosystem_commit=repo.commit, run_id=name, owner_approval=owner,
                  registration_sha256=digest, simulations=len(logs), agrees_with_the_other_side=True, **result)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf8", newline="\n")
    for r in result["comparisons"]:
        print(f"{r['base']} / B10 {r['model']} hop {r['hop']}: {r.get('median', 0):.3f} {r.get('ci95')} {r['n_ok']}/{r['n_units']} {r['verdict']}{' (primary)' * r['primary']}")
    print("exact hops", result["exact_hops"], "complete", result["complete"])


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "pilot":
        pilot(Repository(*sys.argv[2:4]), Path(sys.argv[4]))
    elif len(sys.argv) == 6 and sys.argv[1] == "run":
        run(Repository(*sys.argv[2:4]), sys.argv[4], Path(sys.argv[5]))
    else:
        raise SystemExit(__doc__)
