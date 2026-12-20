"""R06 ablation summary from the frozen G10 summary (no rerun; SIM cycle medians, paired per unit).
Factors on the same 2.0 SoC, model image and SRAM budget (ADR-0024/0025/0026):
  reuse (firmware state)      B6 -> B7      dense full-window recompute vs firmware-managed exact reuse
  hardware state engine       B7 -> B10     the same reuse, state kept by the ring/epoch hardware
  both                        B6 -> B10     (registered R01/H-R pair)
  certificate on reuse        B10 -> B9     ; B7 -> B9 = certificate + hardware state vs firmware reuse
  certificate on dense        B6 -> B8
External and 1.0 baselines -> B10 are listed as well (pu3/f9 only; 'limited').
usage: python ablation.py <v2 dir>  -> evidence/r06/ablation.json"""
import hashlib, json, math, pathlib, sys

SUMMARY_SHA = "3b9d85b73fa36cbfef7233ad913895a52d0e90baf0ff808a28d7aae3afd32605"   # evidence/INDEX.md, G10_REPORT §1
FACTORS = [("reuse_firmware", "B6", "B7"), ("hw_state_engine", "B7", "B10"), ("reuse_plus_hw", "B6", "B10"),
           ("cert_on_hw_reuse", "B10", "B9"), ("cert_plus_hw_vs_fw_reuse", "B7", "B9"), ("cert_on_dense", "B6", "B8")]
EXTERNAL = ["B0", "B1", "B2", "B3", "B4", "B5P", "B5"]


def geomean(v):
    return math.exp(sum(map(math.log, v)) / len(v)) if v else None


def summarise(pairs, base, cand):
    cells = [{"model": p["model"], "hop": p["hop"], "n_ok": p["n_ok"], "n_units": p["n_units"], "median": p["median"],
              "ci95": p["ci95"], "limited": p["limited"]}
             for p in pairs if p["base"] == base and p["cand"] == cand and p["metric"] == "l2" and p.get("median")]
    out = {"base": base, "cand": cand, "ratio": f"L2({base}) / L2({cand}); > 1 means {cand} is faster", "cells": cells}
    for tag, sel in (("all", cells), ("registered", [c for c in cells if not c["limited"]])):
        v = [c["median"] for c in sel]
        out[tag] = {"n_cells": len(v), "geomean": geomean(v), "min": min(v, default=None), "max": max(v, default=None)}
    return out


def main(v2):
    raw = (v2 / "evidence/g10/summary.json").read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != SUMMARY_SHA:
        sys.exit(f"summary.json sha256 {sha} != frozen {SUMMARY_SHA}")
    s = json.loads(raw)
    assert s["exact_failures"] == [], "frozen run has exactness failures"
    pairs = s["pairs"]
    out = {"input": {"path": "evidence/g10/summary.json", "sha256": sha, "analysis_sha256": s["analysis_sha256"]},
           "evidence_class": "SIM (G10 frozen xsim cycle medians); summary only, no new run",
           "factors": {name: summarise(pairs, b, c) for name, b, c in FACTORS},
           "external_to_B10": {b: summarise(pairs, b, "B10") for b in EXTERNAL}}
    # Decomposition check per cell: (B6->B7) x (B7->B10) against the directly measured B6->B10.
    f = out["factors"]
    direct = {(c["model"], c["hop"]): c["median"] for c in f["reuse_plus_hw"]["cells"]}
    a = {(c["model"], c["hop"]): c["median"] for c in f["reuse_firmware"]["cells"]}
    b = {(c["model"], c["hop"]): c["median"] for c in f["hw_state_engine"]["cells"]}
    out["decomposition"] = [{"model": k[0], "hop": k[1], "reuse": a[k], "hw": b[k], "product": a[k] * b[k],
                             "direct": direct[k], "share_of_log_gain_from_reuse": math.log(a[k]) / math.log(direct[k])}
                            for k in sorted(direct) if k in a and k in b]
    dst = v2 / "evidence/r06/ablation.json"
    dst.write_text(json.dumps(out, indent=1) + "\n")
    for name, v in f.items():
        print(f"{name:26s} {v['base']:>3}->{v['cand']:<4} registered {v['registered']['n_cells']:2d} "
              f"gm {v['registered']['geomean'] or 0:8.3f} | all {v['all']['n_cells']:2d} gm {v['all']['geomean'] or 0:8.3f} "
              f"[{v['all']['min'] or 0:.3f}, {v['all']['max'] or 0:.3f}]")
    for b_, v in out["external_to_B10"].items():
        print(f"{b_:>4}->B10 cells {v['all']['n_cells']} gm {v['all']['geomean']:.3f} [{v['all']['min']:.3f}, {v['all']['max']:.3f}]")
    for d in out["decomposition"]:
        print(f"{d['model']:20s} {d['hop']:5d} reuse {d['reuse']:7.3f} x hw {d['hw']:.3f} = {d['product']:7.3f} "
              f"direct {d['direct']:7.3f} reuse share {d['share_of_log_gain_from_reuse']:.3f}")
    print("sha256", hashlib.sha256(dst.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
