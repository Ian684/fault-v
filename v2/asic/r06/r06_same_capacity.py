"""R06 ASIC same-capacity layer: H2 (2.0 SoC, G9 so2) vs H1 (1.0 SoC, W24/W26 final h1c_pg_r1), both 18 x 2 KiB SRAM,
sky130 TT, signed off at 25 MHz with the same tools. Per G10 cell: cycle ratio B10 vs the best baseline H1 can run (B2: 1.0
DMA + DOT4; B0/B1 shown too), then time (same 25 MHz clock), energy per inference (x power ratio) and work per die area.
usage: python r06_same_capacity.py <v2 dir>  -> evidence/r06/same_capacity.json"""
import json, math, sys, hashlib, pathlib
v2 = pathlib.Path(sys.argv[1]); W = pathlib.Path("E:/Codex/Fault_V_W24_Transfer/work/fault-v-asic/ppa/formal_h1/H0_H1_PPA_Report.md")
H2 = {"die_um2": 2644 * 3607, "stdcell_um2": 888000, "power_mW_active": 42.176, "power_mW_idle": 40.589,
      "source": "G09_REPORT §2/§2b, evidence/runs/e45_gls_20261217T051211Z_d26f35/power/summary.json (C08 SAIF)"}
H1 = {"die_um2": 7945990, "stdcell_um2": 437062, "power_mW_active": 33.834, "power_mW_idle": 32.569,
      "source": "W24 H0_H1_PPA_Report.md (final H1 h1c_pg_r1; power from H1 VCD, 'mixed' workload; std cells incl. tap/antenna)",
      "report_sha256": hashlib.sha256(W.read_bytes()).hexdigest() if W.exists() else None}
s = json.load(open(v2 / "evidence/g10/summary.json"))
def geomean(v): return math.exp(sum(map(math.log, v)) / len(v))
pr, ar = H2["power_mW_active"] / H1["power_mW_active"], H2["die_um2"] / H1["die_um2"]
out = {"H2": H2, "H1": H1, "power_ratio_H2_over_H1": round(pr, 4), "die_area_ratio_H2_over_H1": round(ar, 4), "baselines": {}}
for b in ("B0", "B1", "B2"):
    cells = [{"model": p["model"], "hop": p["hop"], "n_ok": p["n_ok"], "cycle_ratio": p["median"],
              "energy_ratio": p["median"] / pr, "work_per_die_area_ratio": p["median"] / ar}
             for p in s["pairs"] if p["base"] == b and p["cand"] == "B10" and p.get("median")]
    out["baselines"][b] = {"cells": cells, **{f"{k}_{f.__name__}": round(f([c[k] for c in cells]), 3)
                           for k in ("cycle_ratio", "energy_ratio", "work_per_die_area_ratio") for f in (geomean, min, max)}}
out["note"] = ("Evidence classes: ROUTED (areas, power at 25 MHz TT) + SIM (G10 cycle medians). Only pu3/f9 cells exist for the "
               "1.0 SoC (speech models exceed its capacity). H1 power is from its own workload ('mixed'), not the G10 cell; "
               "B0-B2 cycles are G10 SIM with data preloaded to DMEM, B10 streams (ADR-0024). Both chips run at the same 25 MHz.")
p = v2 / "evidence/r06/same_capacity.json"; p.write_text(json.dumps(out, indent=1) + "\n")
for b, v in out["baselines"].items():
    print(b, {k: v[k] for k in v if k != "cells"})
print("power", out["power_ratio_H2_over_H1"], "area", out["die_area_ratio_H2_over_H1"])
