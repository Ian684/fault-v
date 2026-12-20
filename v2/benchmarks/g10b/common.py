"""Shared paths, provenance and freeze checks."""
import hashlib
import itertools
import json
import random
import sys
import numpy as np
from pathlib import Path

from g10.freeze_stage2 import git, oid, COMMON_V2

if not sys.flags.isolated:
    raise SystemExit("use python -I")

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[1]
DATA = Path("E:/Codex/Fault_V2_Diamond/data")
ROOT = DATA / "derived/g10b"
REG = HERE / "registry.json"
ORDER = HERE / "run_order.json"
ADR = V2 / "docs/research/ADR/ADR-0037-g10b-ecg-registration.md"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def model(path):
    local = V2 / path
    # Development worktrees may precede the selected model commit.
    return local if local.exists() else DATA.parent / "fault-v/v2" / path


def cells(reg):
    return itertools.product(reg["configs"], reg["models"], reg["hops"])


def order(reg):
    rows = [[*cell, i] for cell in cells(reg) for i in range(reg["units"])]
    random.Random(reg["order_seed"]).shuffle(rows)
    return dict(seed=reg["order_seed"], order=rows)


def locks(reg):
    paths = COMMON_V2 + ["v2/tools/fv2c_b7.py", "final/design/macros/model.v",
                         "v2/models/ptbxl/data.py", "v2/benchmarks/g10",
                         ADR.relative_to(V2.parent).as_posix()]
    return dict(objects={p: oid(p) for p in paths},
                models={m: sha(model(p)) for m, p in reg["models"].items()},
                harness={p.name: sha(p) for p in HERE.glob("*") if p.suffix in (".py", ".svh")},
                python=sys.version, numpy=np.__version__)


def clean():
    if git("status", "--porcelain"):
        raise SystemExit("clean committed tree required")


def frozen():
    reg = read(REG)
    if reg.get("frozen") is not True:
        raise SystemExit("fold 10 sealed until stage 2")
    clean()
    if locks(reg) != reg["locks"] or read(ORDER) != order(reg) or sha(ORDER) != reg["order_sha256"]:
        raise SystemExit("stage-2 inputs changed")
    return reg
