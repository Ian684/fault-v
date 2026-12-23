"""Shared helpers of the P9 items (ADR-0041): H2T source list with replaced files, Verilator preparation, receipts."""
import hashlib, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

P9 = Path(__file__).resolve().parent
V2 = P9.parent
ROOT = V2.parent
sys.path[:0] = [str(V2 / "verify/h2t"), str(V2 / "verify/soc")]
import run as h2t_run  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def wslpath(p):
    p = Path(p).resolve().as_posix()
    return f"/mnt/{p[0].lower()}{p[2:]}"


def wsl(script, *args, timeout=600, stdin=None):
    """Run a bash script file in WSL; returns the completed process (text)."""
    return subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", wslpath(script), *map(str, args)], text=True,
                          capture_output=True, timeout=timeout, encoding="utf8", errors="replace", input=stdin)


def h2t_sources(folder=None):
    """The H2T list. A file of the same name in `folder` replaces the H2T file; other .sv files there are added."""
    files = [Path(p) for p in h2t_run.sources("h2t")]
    if folder:
        own = {p.name: p for p in Path(folder).glob("*.sv")}
        files = [own.pop(p.name, p) for p in files]
        files[2:2] = sorted(own.values())
    return files


DEFAULT = re.compile(r"^(\s*input\s+logic\s*(?:\[[^\]]*\]\s*)?\w+)\s*=\s*[^,/)]+(?=[,\s)])", re.M)


def verilator_copy(files, out):
    """Verilator 5.020 rejects default values on input ports; copy the list without them (the benches drive every port)."""
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for i, f in enumerate(files):
        text = Path(f).read_bytes().decode("utf8", "replace")
        if f.name == "fv2_soc.sv":
            text, n = DEFAULT.subn(r"\1", text)
            assert n >= 2, (f, n)
        name = f"{i:02d}_{f.name}"
        (out / name).write_text(text, encoding="utf8", newline="\n")
        names.append(name)
    (out / "files.f").write_text("\n".join(names) + "\n", newline="\n")


def receipt(name, inputs, evidence="SIM", **extra):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = V2 / "evidence/runs" / f"p9_{name}_{stamp}_{uuid4().hex[:6]}"
    root.mkdir(parents=True)
    git = lambda *a: subprocess.check_output(["git", *a], cwd=ROOT, text=True).strip()
    meta = dict(evidence=evidence, command=" ".join(["python", *sys.argv]), commit=git("rev-parse", "HEAD"),
                dirty=[l for l in git("status", "--short").splitlines()], utc=stamp,
                sha256={Path(p).resolve().relative_to(ROOT).as_posix(): sha(p) for p in sorted(set(map(Path, inputs)))}, **extra)
    (root / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf8")
    return root


def finish(root, results):
    results["pass"] = all(v.get("pass", True) for v in results.values() if isinstance(v, dict))
    (root / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf8")
    print(root.name, "PASS" if results["pass"] else "FAIL")
    return results["pass"]
