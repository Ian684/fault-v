"""LBIST and scan compression of H2: python -B v2/p9/lbist/run.py [collect]   runs all.sh in WSL (`collect`: only reads its results) and writes one receipt."""
import json, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
HERE = Path(__file__).resolve().parent; V2 = HERE.parents[1]; WORK = "/home/anton/fv2_p9/lbist_run"; W = Path("//wsl.localhost/Ubuntu-D" + WORK)
CH, LEN, CIN, COUT, WARM = 64, 126, 2, 2, 16
if "collect" not in sys.argv:
    p = common.wsl(HERE / "all.sh", common.wslpath(V2), WORK, CH, LEN, CIN, COUT, WARM, timeout=3600)
    if "ALL_DONE" not in p.stdout: sys.exit(p.stdout[-3000:] + p.stderr[-3000:])
log = lambda n: (W / f"{n}.log").read_text()
H2D = dict(faults=465836, coverage=99.3466, patterns=5272, chains=8, longest=912, cells=7292)  # v2/asic/h2d, SRAM pins controllable


def coverage(line):
    m = re.search(r"faults (\d+) detected (\d+) untestable (\d+) aborted (\d+) unencodable (\d+) hidden (\d+) open (\d+) coverage ([\d.]+) % \| faults of H2D (\d+) detected (\d+) coverage ([\d.]+)", line)
    k = ("faults", "detected", "untestable", "aborted", "unencodable", "hidden", "open", "coverage", "h2d_faults", "h2d_detected", "h2d_coverage")
    return {a: (float if "coverage" in a else int)(b) for a, b in zip(k, m.groups())}


def patterns(n):
    t = log(n)
    v = list(map(int, re.search(r"VOLUME patterns (\d+) stimulus (\d+) response (\d+) total (\d+) bits, (\d+) shift", t).groups()))
    lost = list(map(int, re.search(r"simulated again: (\d+) lost, (\d+) untestable faults detected, (\d+) unknown", t).groups()))
    return dict(zip(("patterns", "stimulus_bits", "response_bits", "total_bits", "shift_cycles"), v)) | coverage(re.findall(r".*(?:PLAIN|COMPRESSED) .*", t)[-1]) | {"lost_unsound_unknown": lost}


chains = [json.loads(l) for l in log("chains").splitlines()][-1]
curve = {int(m[1]): coverage(m[0]) for m in re.finditer(r"^(\d+) patterns: .*", log("selftest"), re.M)}
curve = {n: {k: v[k] for k in ("coverage", "h2d_coverage")} for n, v in curve.items()}
comp = {n: patterns(n) for n in ("plain", "c22", "c44", "c11", "topup")}
area = {n: float(re.search(r"Chip area for.*?: ([\d.]+)", (W / "area" / f"{n}.stat").read_text())[1]) for n in ("s1", "h2d", "h2l", "test")}
x, y = map(float, re.search(r"SIZE +([\d.]+) +BY +([\d.]+)", (W / "area/sram.size").read_text()).groups())
sram, added = 18 * x * y, area["h2l"] + area["test"] - area["s1"]
slack = {n: float(re.findall(r"([\d.-]+) \(MET\)|([\d.-]+) \(VIOLATED\)", (W / "area" / f"{n}.sta").read_text())[-1][0] or "nan") for n in ("s1", "h2d", "h2l")}
checks = {s: json.loads((W / f"check_{s}.json").read_text()) for s in ("equal", "pdk", "good", "faults", "badtap")}
ratio = {n: comp["plain"]["total_bits"] / comp[n]["total_bits"] for n in ("c22", "c44", "c11")}
loss = {n: comp["plain"]["coverage"] - comp[n]["coverage"] for n in ratio}
res = dict(
    netlist=dict(chains, **json.loads((W / "h2l.insert.json").read_text())),
    without_test_points=re.search(r"round 0: .*", log("points"))[0],
    selftest=dict(cycles_per_pattern=LEN + 1, curve=curve, seconds_at_25_mhz={n: round((n + 1) * (LEN + 1) / 25e6, 3) for n in (65536, 1048576)}),
    compression=dict(runs=comp, times_smaller=ratio, points_lost=loss, **{"pass": ratio["c22"] >= 5 and loss["c22"] <= 1 and all(c["lost_unsound_unknown"] == [0, 0, 0] for c in comp.values())}),
    h2d_plain_scan=H2D | dict(total_bits=2 * H2D["patterns"] * H2D["cells"], shift_cycles=H2D["patterns"] * H2D["longest"]),
    cost=dict(area_um2=area, sram_um2=sram, added_of_logic=added / area["s1"], added_over_h2d=(area["h2l"] + area["test"]) / area["h2d"] - 1, added_with_sram=added / (area["s1"] + sram), worst_setup_ns=slack, **{"pass": min(slack.values()) > 0}),
    checks=checks | {"pass": all(c["pass"] for c in checks.values())})
root = common.receipt("lbist", [*(p for p in HERE.iterdir() if p.is_file()), V2 / "asic/h2d/atpg/atpg.cpp", V2 / "asic/h2d/atpg/net.py", V2 / "asic/h2d/scan_h2d.tcl"], "SYNTH and SIM",
                      parameters=dict(chains=CH, longest=LEN, channels_in=CIN, channels_out=COUT, warm_up=WARM))
for f in ("files.sha256", "gen.log", "insert.log", "chains.log", "points.log", "selftest.log", "st64k.log", "topup.log", "plain.log", "c22.log", "c44.log", "c11.log", "points.json", "g22.svh"): shutil.copy(W / f, root / f)
for n in ("s1", "h2d", "h2l"): shutil.copy(W / "area" / f"{n}.sta", root / f"{n}.sta")
ok = common.finish(root, res)
print(json.dumps({k: res[k] for k in ("compression", "cost")}, indent=1)[:3500]); sys.exit(not ok)
