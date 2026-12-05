"""G8: turn each board build's Tcl result dict (out/<tag>/build.tcl.dict) into out/<tag>/build.json, hash its inputs
(sources.list -> sources.sha256) and outputs (bit, hwh), and write the raw sweep table out/sweep_raw.csv (every
registered build, failures included).  Usage: python collect.py [tag ...]   (default: every out/* directory)"""
import csv
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def tcl_list(s):
    """Minimal Tcl list parser (braces, bare words)."""
    out, i, n = [], 0, len(s)
    while i < n:
        while i < n and s[i].isspace():
            i += 1
        if i >= n:
            break
        if s[i] == "{":
            depth, j = 1, i + 1
            while depth:
                depth += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            out.append(s[i + 1:j - 1]); i = j
        else:
            j = i
            while j < n and not s[j].isspace():
                j += 1
            out.append(s[i:j]); i = j
    return out


def num(v):
    try:
        return int(v)
    except ValueError:
        try:
            return float(v)
        except ValueError:
            return v


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def collect(tag):
    o = os.path.join(HERE, "out", tag)
    p = os.path.join(o, "build.tcl.dict")
    if not os.path.exists(p):
        return dict(tag=tag, pass_=False, note="no result (build did not finish)")
    kv = tcl_list(open(p).read())
    d = {}
    for k, v in zip(kv[0::2], kv[1::2]):
        if k == "util":
            u = tcl_list(v)
            d[k] = {a: dict(zip(("used", "pct"), map(num, tcl_list(b)))) for a, b in zip(u[0::2], u[1::2])}
        elif k == "check_timing":
            u = tcl_list(v)
            d[k] = {a: num(b) for a, b in zip(u[0::2], u[1::2])}
        elif k == "generics":
            d[k] = tcl_list(v)
        else:
            d[k] = num(v)
    # check_timing: every "There is/are N ..." line with N > 0. Lines whose text says the user has a false-path
    # constraint are the declared legal async exceptions (BTN0 synchronizer input, LEDs, UART TX); anything else is
    # an unconstrained endpoint / missing clock and fails the build.
    ct = os.path.join(o, "check_timing.rpt")
    if os.path.exists(ct):
        import re
        hits = [(int(n), t.strip()) for n, t in re.findall(r"There (?:is|are) (\d+) ([^\n]*)", open(ct).read()) if int(n)]
        d["check_timing"] = {t: n for n, t in hits}
        d["unconstrained"] = sum(n for n, t in hits if "false path" not in t)
        d["async_exceptions"] = sum(n for n, t in hits if "false path" in t)
        if d["unconstrained"]:
            d["pass"] = 0
    d["pass"] = bool(d.get("pass"))
    # The source manifest is written once, by the first collect right after the build, and never rewritten: a later
    # collect would hash a later tree. Tags whose manifest was lost carry an INVALID marker and no source hash.
    ss = os.path.join(o, "sources.sha256")
    bad = os.path.join(o, "SOURCES_SHA256_INVALID.txt")
    if not os.path.exists(ss) and not os.path.exists(bad):
        srcs = [l.strip() for l in open(os.path.join(o, "sources.list")) if l.strip()]
        with open(ss, "w") as f:
            for s in srcs:
                f.write(f"{sha(s)}  {os.path.relpath(s, os.path.join(HERE, '..', '..')).replace(os.sep, '/')}\n")
    d["sources_sha256"] = sha(ss) if os.path.exists(ss) else None
    if os.path.exists(bad):
        d["sources_note"] = open(bad).read().strip()
    for k in ("bit", "hwh"):
        f = os.path.join(o, f"{tag}.{k}")
        d[f"{k}_sha256"] = sha(f) if os.path.exists(f) else None
    json.dump(d, open(os.path.join(o, "build.json"), "w"), indent=1)
    return d


def main():
    tags = sys.argv[1:] or sorted(t for t in os.listdir(os.path.join(HERE, "out")) if os.path.isdir(os.path.join(HERE, "out", t)))
    rows = []
    for t in tags:
        d = collect(t)
        u = d.get("util", {})
        rows.append(dict(tag=t, core=d.get("core"), generics=" ".join(d.get("generics", [])),
                         req_mhz=d.get("requested_mhz"), act_mhz=d.get("actual_mhz"), impl_ok=d.get("impl_ok"),
                         wns=d.get("wns"), whs=d.get("whs"), tns=d.get("tns"), ths=d.get("ths"),
                         unconstrained=d.get("unconstrained"), async_exceptions=d.get("async_exceptions"), drc_errors=d.get("drc_errors"),
                         drc_critical=d.get("drc_critical"),
                         **{f"{k}_pct": u.get(k, {}).get("pct") for k in ("LUT", "FF", "BRAM", "DSP")},
                         **{f"{k}_used": u.get(k, {}).get("used") for k in ("LUT", "FF", "BRAM", "DSP")},
                         timing_ok=d.get("timing_ok"), passed=d.get("pass"), bit_sha256=d.get("bit_sha256")))
        print(t, "PASS" if d.get("pass") else "FAIL", d.get("wns"), d.get("whs"), d.get("check_timing"),
              d.get("drc_errors"), d.get("util_max_pct"))
    if not sys.argv[1:]:
        with open(os.path.join(HERE, "out", "sweep_raw.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
