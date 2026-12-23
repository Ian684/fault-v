"""Shows that extension.py accepts a correct extension run and board run and refuses changed ones. Opens no test data.

  python -I test_extension.py <ecosystem repository> <commit>

The commit needs the registration of LAB04, its pilot and the owner's approval. Everything else is invented here: the runs
are the pilot's traces of the tune fold with stretched clocks (those of B3 stand for B0, B1 and B2, the same chip), and the
folders of the registered run, the extension and the board lie over the repository in memory.
"""
import contextlib
import copy
import io
import json
import random
import sys
import tarfile
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extension as e  # noqa: E402
from extension import a  # noqa: E402
from test_audit import stretch  # noqa: E402

RUN, BOARD, BASE, BUILD = ("lab04-own-run-20270101T000000Z-aa", "lab04-board-20270101T010000Z-bb", "lab04-registered-20261231T000000Z-cc",
                           "lab04-bitstreams-20261231T000000Z-dd")
SHELLS = dict(soc10=("B0", "B1", "B2"), zmmul=("B3",), pico=("B4",), cv32=("B5",))


def dumps(x):
    return json.dumps(x).encode()


def pack(logs):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tar:
        for name, text in logs.items():
            info = tarfile.TarInfo(name + ".log")
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


class Overlay(a.Repository):
    """The real repository with invented files over it."""
    files, history = {}, "aaaa 1000"

    def read(self, path):
        return self.files[path] if path in self.files else super().read(path)

    def names(self, folder):
        mine = {p[len(folder) + 1:].split("/")[0] for p in self.files if p.startswith(folder + "/")}
        return sorted(mine | set(() if folder.split("/")[-1] in (RUN, BOARD, BASE, BUILD) else super().names(folder)))

    def git(self, *args):
        if args[:2] == ("ls-tree", "-r"):
            folder = args[-1].split(":", 1)[1]
            return "\n".join(sorted(p[len(folder) + 1:] for p in self.files if p.startswith(folder + "/"))).encode()
        return self.history.encode() if args[0] == "log" else super().git(*args)


def shell_format(log):
    """A trace of a testbench as the ecosystem's shell writes it: no DONE line, and the number of bad accesses for every core."""
    rows = [line for line in log.splitlines() if line != "DONE"]
    rows[-2] = " ".join([*rows[-2].split()[:4], "bad_access=0"])
    return "\n".join(rows) + "\n"


def folder(name, files, **receipt):
    """An evidence folder with a receipt that fits."""
    receipt |= dict(run_id=name, files={n: a.sha(d) for n, d in files.items()})
    return {f"evidence/{name}/{n}": d for n, d in (files | {"receipt.json": dumps(receipt)}).items()}


def correct(reg, digest, traces):
    """The parts of a correct extension, before any file is made of them."""
    rng, logs = random.Random(2), {}
    for core in e.ALL_CORES:
        for m, h, _ in a.CELLS:
            for u in reg["units"]:
                like, slow = ("B3", dict(B0=900, B1=130, B2=105)[core]) if core in e.OWN_CORES else (core, 100)
                logs[f"{core}_{m}_{h}_{u}"] = stretch(traces[f"{like}_{m}_{h}_tune"], slow + rng.randint(0, 9))
    ext = dict(lab04_registration_sha256=digest, cores=list(e.OWN_CORES), primary=list(e.OWN_PRIMARY), locked_files={"tests/lab04_board/host.py": a.sha(b"host")},
               b2_thresholds={e.cell(m, h): "1,1,1" for m, h, _ in a.CELLS})
    parts = dict(ext=ext, base={k: v for k, v in logs.items() if k[:2] in a.CORES}, shell={k: shell_format(v) for k, v in logs.items()}, host=b"host",
                 status={k: dict(status="OK", memory_sha256=a.sha(k.encode())) for k in logs}, records={c: {} for c in e.ALL_CORES}, traces={c: {} for c in e.ALL_CORES})
    for key, log in parts["shell"].items():
        writes, ((end, _), (_, stack)) = e.events(e.complete(log))
        kind, value = end.split("=")
        parts["records"][key[:2]][key] = dict(done=True, halted=kind == "trap", cause=int(value) if kind == "cause" else 0, overflow=False, bad_access=0, stack_low=int(stack, 16))
        parts["traces"][key[:2]][key] = np.array([(word, cycle) for cycle, word in writes], dtype="<u4")
    return parts


def table(reg, parts, want, b10):
    """What the other side would publish for these parts."""
    logs = {k: e.complete(v) for k, v in parts["shell"].items()}
    differ = sorted(k for k, v in parts["base"].items() if not e.equal(logs[k], v))
    return json.loads(json.dumps(e.judge(reg, logs, parts["status"], want, b10))) | dict(repeated_runs=360, repeated_runs_that_differ=differ)


def world(repo, digest, parts, theirs, board_differs):
    """Makes every file of the invented folders from the parts."""
    ext, contract = parts["ext"], dumps(parts["ext"])
    ed, bits = a.sha(contract), {f"{s}.bit": a.sha(s.encode()) for s in SHELLS}
    files = {e.CONTRACT: contract, "tests/lab04_board/host.py": parts["host"]}
    files |= folder(BASE, {"traces.tar.gz": pack(parts["base"])}, exit=0, registration_sha256=digest, evidence_level="SIM")
    files |= folder(RUN, {"traces.tar.gz": pack(parts["shell"]), "runs.json": dumps(parts["status"]), "audit.json": dumps(theirs)},
                    exit=0, part="run", evidence_level="SIM", extension_sha256=parts.get("names", ed), lab04_registration_sha256=digest)
    plan = dict(extension_sha256=ed, simulated=RUN, bitstreams=BUILD, files=bits, builds=[dict(bitstream=f"{s}.bit", configs=list(c)) for s, c in SHELLS.items()],
                runs={c: [dict(key=k, memory_sha256=a.sha(k.encode()), bss_end=int(parts["shell"][k].splitlines()[-1].split()[1], 16)) for k in rows if k in parts["shell"]]
                      for c, rows in parts["records"].items()})
    files |= folder(BUILD, {}, exit=0, shells={s: dict(bitstream_sha256=bits[f"{s}.bit"]) for s in SHELLS})
    raw = {"plan.json": dumps(plan)}
    for shell_name, configs in SHELLS.items():
        for c in configs:
            out = io.BytesIO()
            np.savez(out, **parts["traces"][c])
            raw[f"board/{c}.traces.npz"] = out.getvalue()
            raw[f"board/{c}.json"] = dumps(dict(plan_sha256=a.sha(raw["plan.json"]), bitstream_sha256=parts.get("bit", {}).get(c, bits[f"{shell_name}.bit"]), clock_mhz=50.0,
                                                host_sha256=ext["locked_files"]["tests/lab04_board/host.py"], traces_sha256=a.sha(out.getvalue()), runs=parts["records"][c]))
    raw["audit.json"] = dumps(dict(runs=720, runs_that_differ=board_differs))
    repo.files = files | folder(BOARD, raw, exit=0, evidence_level="BOARD_MEASURED")


def main(path, commit):
    repo = Overlay(path, commit)
    reg, digest = a.registration(repo)
    pilot, units, rng = a.unpack(a.archive(repo, "evidence/" + reg["pilot"])[1]["traces.tar.gz"]), reg["units"], random.Random(1)
    refs = a.references([((m, h), (m, h, n, np.load(a.DATA / "tune" / f"{m}.npy", allow_pickle=False)[:n * h])) for m, h, n in a.CELLS])
    want = {(m, h, u): refs[m, h] for m, h, _ in a.CELLS for u in units}
    b10 = {(m, h, u): dict(status="OK", exact=True, errors=[], l2=[rng.randint(5000, 6000) for _ in range(5000 // h)],
                           cls=[c for c, _ in refs[m, h]] + [0] * (5000 // h - n)) for m, h, n in a.CELLS for u in units}
    e.test_references, a.b10_records = lambda reg: want, lambda units: b10                  # no test data in this program
    out = Path(tempfile.mkdtemp()) / "out.json"

    right = correct(reg, digest, pilot)
    published = table(reg, right, want, b10)

    def run(edit=None, history="aaaa 1000", which=("simulation", "board"), report=False, board_differs=()):
        """report: the other side saw the change too and published what follows from it."""
        parts = {k: copy.deepcopy(v) if k in ("ext", "status", "records") else {c: dict(rows) for c, rows in v.items()} if k == "traces" else
                 dict(v) if isinstance(v, dict) else v for k, v in right.items()}
        if edit:
            edit(parts)
        world(repo, digest, parts, table(reg, parts, want, b10) if report else published, dict(board_differs))
        repo.history = history
        with contextlib.redirect_stdout(io.StringIO()):
            for w in which:
                getattr(e, w)(repo, RUN if w == "simulation" else BOARD, out)
                yield json.loads(out.read_text())

    good = list(run())
    assert good[0]["complete"] and good[0]["of_these_different"] == [] and [r["base"] for r in good[0]["comparisons"][:3]] == list(e.OWN_CORES)
    assert good[1]["verdict"] == "PASS" and good[1]["equal_to_the_simulation"] == 720
    hops = sum(n for *_, n in a.CELLS)
    assert good[0]["exact_hops"] == 3 * 30 * hops and good[1]["status_writes_equal"] == sum(len(e.events(e.complete(v))[0]) for v in e.simulated(repo, RUN)[3].values())
    print("accepted: 720 simulations and 720 board runs,", good[1]["status_writes_equal"], "status writes")

    k0, k5 = f"B0_ecg5_gap_64_{units[3]}", f"B5_ecg5_flat_32_{units[7]}"

    def line(key, index, column, value, where="shell"):
        def edit(p):
            rows = [r.split(" ") for r in p[where][key].splitlines()]
            rows[index][column] = value(rows[index][column])
            p[where][key] = "\n".join(map(" ".join, rows)) + "\n"
        return edit

    def put(*path_and_value):
        *way, name, value = path_and_value

        def edit(p):
            for step in way:
                p = p[step]
            p[name] = value
        return edit

    def cell_of(column):
        def edit(p):
            p["traces"]["B0"][k0] = p["traces"]["B0"][k0].copy()
            p["traces"]["B0"][k0][5, column] ^= 1
        return edit

    flip = lambda w: f"{int(w, 16) ^ 1:08x}"  # noqa: E731
    more = lambda c: str(int(c) + 1)  # noqa: E731
    count = 0
    refused = {      # what the program must not accept at all
        "contract changed after its first commit": dict(history="aaaa 1000\nbbbb 900"),
        "contract committed after the start of the run": dict(history="aaaa 1900000000"),
        "contract of another registration": dict(edit=put("ext", "lab04_registration_sha256", "0" * 64)),
        "other cores": dict(edit=put("ext", "cores", ["B0", "B1"])),
        "other primary comparison": dict(edit=put("ext", "primary", ["B1", "ecg5_flat", 32])),
        "unknown thresholds": dict(edit=put("ext", "b2_thresholds", "ecg5_flat_32", "9,9,9")),
        "a locked file that changed": dict(edit=put("host", b"other")),
        "a run under another contract": dict(edit=put("names", "0" * 64)),
        "a simulation left out": dict(edit=lambda p: (p["shell"].pop(k0), p["status"].pop(k0))),
        "a wrong word that is not reported": dict(edit=line(k0, 4, 3, flip), which=("simulation",)),
        "a run of B5 with another cycle that is not reported": dict(edit=line(k5, 4, 1, more), which=("simulation",)),
        "another bitstream on the board": dict(edit=put("bit", dict(B4="0" * 64)), which=("board",)),
        "a failed board run that is not reported": dict(edit=put("records", "B5", k5, dict(error="transfer")), which=("board",)),
        "another word on the board": dict(edit=cell_of(0), which=("board",)),
        "another cycle on the board": dict(edit=cell_of(1), which=("board",)),
        "another stack on the board": dict(edit=put("records", "B5", k5, "stack_low", 0x10003000), which=("board",)),
        "another end on the board": dict(edit=put("records", "B0", k0, "cause", 3), which=("board",)),
        "a bad access on the board": dict(edit=put("records", "B5", k5, "bad_access", 1), which=("board",)),
        "an overflow of the recorder": dict(edit=put("records", "B5", k5, "overflow", True), which=("board",)),
    }
    for name, how in refused.items():
        try:
            list(run(**how))
        except a.Wrong:
            count += 1
            continue
        raise SystemExit(f"NOT NOTICED: {name}")

    # what it must report as it is, when the other side reports the same
    r = next(run(line(k0, 4, 3, flip), which=("simulation",), report=True))
    bad = next(x for x in r["comparisons"] if (x["base"], x["model"], x["hop"]) == ("B0", "ecg5_gap", 64))
    assert not r["complete"] and bad["verdict"] == "INCOMPLETE" and bad["failed_or_missing"] == [units[3]]
    for where in (line(k5, 4, 3, flip), line(k5, 4, 1, more), line(k5, -1, 2, lambda s: "10003000")):
        assert next(run(where, which=("simulation",), report=True))["of_these_different"] == [k5]
        count += 1
    r = next(run(put("records", "B5", k5, dict(error="transfer")), which=("board",), board_differs={k5: "transfer"}))
    assert r["verdict"] == "FAIL" and r["different"] == {k5: "transfer"} and r["equal_to_the_simulation"] == 719
    print("OK", count + 2, "changes noticed")


if __name__ == "__main__":
    main(*sys.argv[1:])
