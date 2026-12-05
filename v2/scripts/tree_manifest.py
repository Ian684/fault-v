"""E01 supplement: per-file SHA256 of the local (unpublished) Fault-V 1.0 W24/W25/W26 workspace trees.

Read-only: opens every file for reading only and never follows directory symlinks out of the tree.
Symlinks are recorded with their target, unreadable files with the error (nothing is skipped silently).
Output: gzip JSON lines (one record per file) + a summary JSON with counts, bytes and the hash of the list.

Usage: python tree_manifest.py <root> <out_prefix> [subdir ...]
"""
import gzip
import hashlib
import json
import os
import sys
import time


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def main():
    root, out, subs = sys.argv[1], sys.argv[2], sys.argv[3:] or ["."]
    t0, n, nbytes, errs, links = time.time(), 0, 0, 0, 0
    lst = hashlib.sha256()
    with gzip.open(out + ".jsonl.gz", "wt", encoding="utf-8") as g:
        for sub in subs:
            for dp, dns, fns in os.walk(os.path.join(root, sub), followlinks=False):
                dns.sort()
                for fn in sorted(fns):
                    p = os.path.join(dp, fn)
                    rel = os.path.relpath(p, root).replace(os.sep, "/")
                    rec = {"path": rel}
                    try:
                        if os.path.islink(p):
                            rec["symlink"] = os.readlink(p); links += 1
                        else:
                            rec["size"] = os.path.getsize(p); rec["sha256"] = sha_file(p); nbytes += rec["size"]
                    except OSError as e:
                        rec["error"] = str(e); errs += 1
                    line = json.dumps(rec, sort_keys=True)
                    g.write(line + "\n"); lst.update((line + "\n").encode())
                    n += 1
    summ = dict(root=root, subdirs=subs, files=n, bytes=nbytes, symlinks=links, errors=errs,
                list_sha256=lst.hexdigest(), seconds=round(time.time() - t0, 1),
                utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    json.dump(summ, open(out + ".summary.json", "w"), indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
