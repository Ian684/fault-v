"""E01: SHA256 identity manifest of the frozen Fault-V 1.0 baseline (read-only; modifies nothing it hashes).

Hashes every git-tracked file at the baseline commit (via `git show`, so the working tree can't leak in),
plus selected local-only artifacts (W26 delivery, W24 transfer). Missing artifacts are recorded as MISSING.
"""
import hashlib
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ROOT = os.environ.get("FAULTV1_LOCAL_ROOT", r"E:\Codex\Fault_V_W24_Transfer")
LOCAL = {  # logical label -> path under the local (unpublished) Fault-V 1.0 workspace
    "w26/Fault-V_W26.zip": "work/fault-v-asic/w26/delivery/Fault-V_W26.zip",
    "w26/Fault-V_W26/SHA256SUMS": "work/fault-v-asic/w26/delivery/Fault-V_W26/SHA256SUMS",
    "w26/Fault-V_W26/manifest.json": "work/fault-v-asic/w26/delivery/Fault-V_W26/manifest.json",
    "w25/W25_Evidence_Manifest.json": "work/fault-v-asic/week25_closure/W25_Evidence_Manifest.json",
    "tools/librelane-pinned.tar": "librelane-pinned.tar",
}


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def main(commit, out):
    raw = subprocess.check_output(["git", "ls-tree", "-r", "-z", commit], cwd=REPO)
    items = []
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        _, typ, oid = meta.split()
        if typ == b"blob":
            items.append((path.decode("utf-8"), oid.decode()))
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=REPO, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    entries = {}
    for path, oid in items:
        proc.stdin.write(oid.encode() + b"\n")
        proc.stdin.flush()
        header = proc.stdout.readline().split()
        size = int(header[2])
        blob = proc.stdout.read(size)
        proc.stdout.read(1)  # trailing LF
        entries[path] = dict(sha256=hashlib.sha256(blob).hexdigest(), bytes=size, git_oid=oid)
    proc.stdin.close()
    proc.wait()
    local = {}
    for label, rel in LOCAL.items():
        p = os.path.join(_ROOT, rel)
        local[label] = dict(sha256=sha_file(p), bytes=os.path.getsize(p)) if os.path.exists(p) else "MISSING"
    key = {k: v for k, v in entries.items() if k.endswith((".bit", ".hwh", ".sv", ".v", ".sdc", ".lib", ".lef"))
           or "programs" in k or k.endswith(("PPA_Report.md", "comparison.json", "cnn_manifest.json"))}
    tags = subprocess.check_output(["git", "tag", "--points-at", commit], cwd=REPO, text=True).split()
    m = dict(baseline_commit=commit, tags_at_commit=tags, tracked_files=len(entries),
             tracked_bytes=sum(e["bytes"] for e in entries.values()), files=entries, local_artifacts=local,
             key_artifact_count=len(key),
             notes=["GDS/SPEF/DEF are not in git (README: GitHub Releases / local W26 package); "
                    "release v1.0.0 has no assets (checked via GitHub API 2026-12-03) -> W26 zip hashed locally.",
                    "Hashes taken from git objects at the baseline commit, not the working tree."])
    with open(out, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: m[k] for k in ["baseline_commit", "tags_at_commit", "tracked_files", "tracked_bytes",
                                        "key_artifact_count"]}, indent=1))
    print(json.dumps(local, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
