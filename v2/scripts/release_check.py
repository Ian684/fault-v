"""Offline E55 checks. All paths except the manifest itself are relative to --root."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys


SHA = r"[0-9a-fA-F]{64}"
DEFINITION = re.compile(r"(?:\|\s*`?([\w.-]+)`?\s*\||#+\s+`?(EV-[\w.-]+)`?(?:\s|$))")


def local(root, name):
    path = Path(name)
    if (path.anchor or ".." in path.parts or ":" in name or "\\" in name
            or any(part.endswith((" ", ".")) for part in path.parts)):
        raise ValueError(f"outside root or invalid path: {name}")
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise ValueError(f"linked path: {name}")
    if not current.resolve().is_relative_to(root):
        raise ValueError(f"outside root: {name}")
    return current


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(root, inputs, manifest):
    files = {}

    def collect(path):
        name = path.relative_to(root).as_posix()
        local(root, name)
        if path.is_dir():
            for child in path.iterdir():
                collect(child)
        elif path.is_file():
            files[name] = dict(path=name, size=path.stat().st_size, sha256=digest(path))
        else:
            raise ValueError(f"missing or not a file: {name}")

    for name in inputs:
        collect(local(root, name))
    if not files:
        raise ValueError("empty selection")
    with manifest.open("x", encoding="utf-8", newline="\n") as out:
        json.dump([files[k] for k in sorted(files)], out, indent=2)
        out.write("\n")
    print(f"manifest written: {len(files)} files")
    return []


def git_version(root, name):
    """`path@commit`: the bytes that commit checks out here (git's eol/attribute filters applied)."""
    import subprocess
    rel, commit = name.rsplit("@", 1)
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ValueError(f"invalid commit in {name}")
    local(root, rel)  # same path rules as a working-tree file
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-prefix"], capture_output=True, text=True, check=True).stdout.strip()
    out = []
    for mode in ("--filters", "blob"):   # checked-out bytes (eol filters), then the bytes git stores
        args = ["cat-file", "--filters", f"{commit}:{top}{rel}"] if mode == "--filters" else ["cat-file", "blob", f"{commit}:{top}{rel}"]
        r = subprocess.run(["git", "-C", str(root)] + args, capture_output=True)
        if r.returncode:
            raise ValueError(f"not in git: {name}")
        out.append(hashlib.sha256(r.stdout).hexdigest())
    return out


HISTORIC = "[historic: unverifiable]"
DATA_PREFIXES = ("data/", "../data/")


def data_file(root, name):
    """Datasets live outside the repository, in <repo>/../data (never in the release archive)."""
    rel = name.split("data/", 1)[1]
    base = (root.parent.parent / "data").resolve()
    path = (base / rel).resolve()
    if not path.is_relative_to(base):
        raise ValueError(f"outside data root: {name}")
    return path


def check_file(root, name, expected, size=None):
    if name.startswith(DATA_PREFIXES):
        try:
            path = data_file(root, name)
            if not path.is_file():
                return f"missing data file: {name}"
            actual = digest(path)
        except (OSError, ValueError) as exc:
            return str(exc)
        return None if actual == expected.lower() else f"{name}: sha256 mismatch: expected {expected}, got {actual}"
    if "@" in name:
        try:
            actual = git_version(root, name)
        except (OSError, ValueError, Exception) as exc:
            return str(exc)
        return None if expected.lower() in actual else f"{name}: sha256 mismatch: expected {expected}, got {' / '.join(actual)}"
    try:
        path = local(root, name)
        if not path.is_file():
            return f"missing file: {name}"
        actual = digest(path)
        errors = []
        if size is not None and path.stat().st_size != size:
            errors.append("size mismatch")
        if actual != expected.lower():
            errors.append(f"sha256 mismatch: expected {expected}, got {actual}")
        if errors:
            return f"{name}: {', '.join(errors)}"
    except (OSError, ValueError) as exc:
        return str(exc)


def verify(root, manifest):
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("expected nonempty JSON array")
    errors = []
    seen = set()
    for i, row in enumerate(entries, 1):
        if (not isinstance(row, dict) or not isinstance(row.get("path"), str)
                or not row["path"] or row["path"] in seen
                or Path(row["path"]).as_posix() != row["path"]
                or type(row.get("size")) is not int or row["size"] < 0
                or not isinstance(row.get("sha256"), str)
                or not re.fullmatch(SHA, row["sha256"])):
            errors.append(f"invalid or duplicate manifest entry {i}")
            continue
        seen.add(row["path"])
        error = check_file(root, row["path"], row["sha256"], row["size"])
        if error:
            errors.append(error)
    print(f"manifest: {len(entries)} entries")
    return errors


def receipts(root, line, hashes):
    """Resolve the index's checksum lists, Markdown tables and inline run receipts."""
    if not hashes:
        return []
    checksum = re.fullmatch(rf"({SHA})\s+\*?(.+)", line)
    if checksum:
        return [(checksum[2], checksum[1])]
    paths = re.findall(r"`([^`]+)`", line)
    run = re.search(rf"([\w.-]+) sha256 ({SHA})", line, re.I)
    if run and paths and paths[0].endswith("/") and len(hashes) == 1:
        return [(paths[0] + run[1], run[2])]
    cells = [s.strip() for s in line.strip("|").split("|")]
    if len(cells) < 2 or not re.search(SHA, cells[-1]) or (
            len(cells) <= 3 and not re.fullmatch(rf"`?{SHA}`?", cells[-1])):
        raise ValueError("no associated file path")
    artifact, field = cells[-2:]
    paths = re.findall(r"`([^`]+)`", artifact) or [artifact]
    if "(full list)" in field:
        return [(paths[-1], hashes[0])]
    base = paths[0]
    if not base.endswith("/") and len(hashes) == 1:
        return [(base, hashes[0])]
    if not base.endswith("/"):
        raise ValueError("ambiguous artifact paths")
    pairs = []
    for label, sha in re.findall(rf"([\w.-]+)\s+`?({SHA})", field):
        if label in ("GDS", "netlist"):
            # These files are external to Git. Resolve their names by digest.
            listing = local(root, base + "large_artifacts.sha256").read_text(encoding="utf-8")
            names = re.findall(rf"^{sha}\s+\*?(.+)$", listing, re.M)
            if len(names) != 1:
                raise ValueError(f"unresolved {label} in large_artifacts.sha256")
            label = names[0]
        pairs.append((base + label, sha))
    return pairs


def audit_index(root, errors):
    ids = set()
    count = matched = total = 0
    index = local(root, "evidence/INDEX.md").read_text(encoding="utf-8-sig")
    for number, raw in enumerate(index.splitlines(), 1):
        line = raw.strip()
        where = f"INDEX.md:{number}"
        match = DEFINITION.match(line)
        if match:
            ids.add(match[1] or match[2])
        if HISTORIC in line:
            # Kept for the record, explicitly not a release receipt; reported, never counted as a match.
            print(f"WARN {where} historic, not verifiable: {line[:160]}")
            continue
        short = re.findall(r"[a-fA-F0-9]{8,63}…", line)
        if short:
            errors.append(f"{where} incomplete digest(s): {', '.join(short)}")
        hashes = re.findall(rf"\b{SHA}\b", line)
        total += len(hashes)
        try:
            pairs = receipts(root, line, hashes)
            if len(pairs) != len(hashes):
                raise ValueError("unresolved digest")
            cells = line.strip("|").split("|")
            if (not pairs and match and line.startswith("| EV-") and len(cells) == 4
                    and cells[-1].strip() not in ("", "-", "—")
                    and not cells[-1].strip().startswith("see ")):
                raise ValueError("invalid digest")
        except (OSError, ValueError) as exc:
            errors.append(f"{where} {exc}: {line}")
            continue
        for path, sha in pairs:
            count += 1
            name = path.removeprefix("*").removeprefix("v2/")
            error = check_file(root, name, sha)
            if error:
                errors.append(f"{where} {error}")
            else:
                matched += 1
    print(f"index: {total} full digests, {count} file checks, {matched} exact matches")
    return ids


def audit_acceptance(root, ids, errors):
    cited = set()
    with local(root, "docs/acceptance/ACCEPTANCE.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        if "evidence_id" not in (rows.fieldnames or []):
            raise ValueError("missing evidence_id column")
        for row in rows:
            if row["evidence_id"] is None or None in row:
                errors.append(f"malformed acceptance row {rows.line_num}")
                continue
            refs = re.sub(r"\bADR-\d+(?:\s+s\d+)?\b", "", row["evidence_id"])
            for ref in re.split(r"[,;\s]+", refs):
                if not ref:
                    continue
                cited.add(ref)
                if ref not in ids:
                    errors.append(f"{row.get('ID')}: missing evidence ID: {ref}")
    print(f"acceptance: {len(cited)} unique evidence IDs, {len(cited - ids)} missing")


def audit(root):
    errors = []
    for doc in ("LICENSE", "CHANGELOG.md", "RUNBOOK.md"):
        if not local(root, doc).is_file():
            errors.append(f"missing release document: {doc}")
    try:
        ids = audit_index(root, errors)
        audit_acceptance(root, ids, errors)
    except (OSError, ValueError, csv.Error) as exc:
        errors.append(str(exc))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("audit", help="check documents and acceptance evidence")
    create = commands.add_parser("build", help="create a new JSON manifest")
    create.add_argument("manifest", type=Path)
    create.add_argument("inputs", nargs="+", help="relative files or directories")
    commands.add_parser("verify", help="check listed files").add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve(strict=True)
        if args.action == "build":
            errors = build(root, args.inputs, args.manifest)
        elif args.action == "verify":
            errors = verify(root, args.manifest)
        else:
            errors = audit(root)
    except (OSError, ValueError, csv.Error) as exc:
        errors = [str(exc)]
    for error in errors:
        print("ERROR", error)
    print(f"FAIL ({len(errors)} issues)" if errors else "OK")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
