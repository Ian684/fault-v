"""Open item from ADR-0032 (H2T-4 verification): does the H2 sequencer's
`assign w_valid = (st == S_FILL) ? (fw < rwords(fr)) : ew_valid;` (a function reading module state inside a continuous
assignment) change any H2 RTL simulation result? Runs H2's C08 SoC test twice in xsim: the H2 RTL as is, and with only
that line rewritten to index r_words[fr] directly (copy in the receipt; v2/rtl is not modified). Equal results =
the pattern is harmless in H2. From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/probe_h2_wvalid.py"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run  # noqa: E402

V2 = HERE.parents[1]
SEQ = V2 / "rtl/state/fv2_seq.sv"
OLD = "assign w_valid = (st == S_FILL) ? (fw < rwords(fr)) : ew_valid;"
NEW = "assign w_valid = (st == S_FILL) ? (fw < r_words[fr]) : ew_valid;"

if __name__ == "__main__":
    root = run.receipt("probe_h2_wvalid", extra=[Path(__file__)], stage="h2t4")
    text = SEQ.read_text(encoding="utf-8")
    assert text.count(OLD) == 1, "pattern not found once"
    patched = root / "fv2_seq_wvalid_fixed.sv"
    patched.write_text(text.replace(OLD, NEW), encoding="utf-8")
    result = {}
    for name, seq in (("h2_as_is", SEQ), ("h2_wvalid_fixed", patched)):
        files = [seq if p == SEQ else p for p in run.H2]
        run.sources = lambda target, files=files: files          # H2 list with the one file swapped
        sub = root / name
        sub.mkdir()
        run.soc(sub, "h2")
        log = (sub / "work_h2" / "soc.log").read_text()
        result[name] = {"out": re.findall(r"^OUT .*", log, re.M), "end": re.findall(r"^END .*", log, re.M)}
    same = result["h2_as_is"] == result["h2_wvalid_fixed"]
    result["verdict"] = "SAME (pattern harmless for C08)" if same else "DIFFERENT"
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: (v["end"] if isinstance(v, dict) else v) for k, v in result.items()}, indent=1))
