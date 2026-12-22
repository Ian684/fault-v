"""Compare a tree with the list tree_manifest.py made of it: every path and size, then the SHA-256 of a seeded sample. Read-only.

python v2/scripts/tree_check.py <tree> <manifest.jsonl.gz> <result.json> [<sample size, default 3000>]
The sample is taken from the files below 4 MB. A larger file whose content changed without a change of size or modification time is not caught;
files with a modification time after the manifest are listed and all of them are hashed.
"""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

root, listing, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
want = {r["path"]: r for r in map(json.loads, gzip.open(listing, "rt", encoding="utf-8"))}
made, seen, unread = listing.stat().st_mtime, {}, []


def walk(folder):
    for e in os.scandir(folder):
        try:
            if e.is_dir(follow_symlinks=False) and not e.is_junction():
                walk(e.path)
            else:
                s = e.stat(follow_symlinks=False)
                seen[Path(e.path).relative_to(root).as_posix()] = s.st_size, s.st_mtime
        except OSError as x:
            unread.append((e.path, repr(x)[:80]))


walk(root)
hashed = {p: r for p, r in want.items() if r.get("sha256") and p in seen}
size = sorted(p for p, r in hashed.items() if r["size"] != seen[p][0])
later = sorted(p for p, (_, t) in seen.items() if t > made)
sample = sorted(set(random.Random(20261222).sample(sorted(p for p, r in hashed.items() if r["size"] < 4 << 20), int(sys.argv[4]) if len(sys.argv) > 4 else 3000)) | {p for p in later if p in hashed})


def sha(p):
    with open(root/p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


with ThreadPoolExecutor(8) as pool:
    changed = [p for p, h in zip(sample, pool.map(sha, sample)) if h != hashed[p]["sha256"]]
result = dict(utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), tree=str(root), manifest=str(listing), manifest_sha256=hashlib.sha256(listing.read_bytes()).hexdigest(),
              entries=len(want), present=len(set(want) & set(seen)), missing=sorted(set(want)-set(seen))[:50], missing_count=len(set(want)-set(seen)),
              new=sorted(set(seen)-set(want))[:50], new_count=len(set(seen)-set(want)), size_changed=size[:50], modified_after_manifest=later[:50],
              modified_after_manifest_count=len(later), rehashed=len(sample), rehashed_bytes=sum(hashed[p]["size"] for p in sample), hash_changed=changed, unreadable=unread[:50])
result["unchanged"] = not (result["missing_count"] or result["new_count"] or size or changed)
out.write_text(json.dumps(result, indent=1)+"\n", encoding="utf-8", newline="\n")
print(json.dumps({k: v if not isinstance(v, list) else v[:8] for k, v in result.items()}, indent=1))
