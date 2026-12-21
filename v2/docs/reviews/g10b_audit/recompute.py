"""Read-only ADR-0037 replay. Run with python -I recompute.py [raw_directory]."""
import hashlib
import itertools
import json
import random
import statistics
import sys
from pathlib import Path

import numpy as np

if not sys.flags.isolated or not __debug__:
    raise SystemExit("use python -I without -O")

V2 = Path(__file__).resolve().parents[3]
BENCH = V2 / "benchmarks/g10b"
RUNS = V2 / "evidence/runs"
SIM = RUNS / "g10b_frozen_20261221T015517Z_2f2a079"
ACC = RUNS / "g10b_test_accuracy_20261221T015848Z_86d6433"
GATE = RUNS / "g10b_gate_20261220T143133Z_74b09b1"
RAW = Path(sys.argv[1] if len(sys.argv) > 1 else
           "E:/Codex/Fault_V2_Diamond/data/derived/g10b/frozen/runs")
MODELS = ["ecg5_flat", "ecg5_gap"]
HOPS = [32, 64, 128, 256]
CONFIGS = ["B10", "B7", "B6"]
GRID = list(itertools.product(CONFIGS, MODELS, HOPS))


def read(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def crlf(path):
    return sha(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def verify():
    lines = (SIM / "raw_cells.sha256").read_text().splitlines()
    hashes = {name: digest for digest, name in (s.split(" *") for s in lines)}
    assert len(lines) == len(hashes) == 720
    assert set(hashes) == {p.name for p in RAW.glob("*.json")}
    total = 0
    for name, digest in hashes.items():
        data = (RAW / name).read_bytes()
        assert sha(data) == digest, name
        total += len(data)
    print("Verified", len(hashes), "files,", total, "bytes")
    return hashes


def provenance():
    reg = read(BENCH / "registry.json")
    meta = read(SIM / "meta.json")
    assert reg["frozen"] and reg["primary"] == dict(model=MODELS[0], hop=32, metric="l2")
    assert (reg["configs"], list(reg["models"]), reg["hops"]) == (CONFIGS, MODELS, HOPS)
    assert reg["statistics"] == dict(warmup=3, seed=20261203, draws=2000, min_diff=.05)
    assert meta["overhead"] and meta["evidence_class"] == "SIM" and not meta["dirty"]
    assert meta["locks"] == reg["locks"]
    for m, path in reg["models"].items():
        assert sha((V2 / path).read_bytes()) == reg["locks"]["models"][m]
    for name, digest in reg["locks"]["harness"].items():
        assert sha((BENCH / name).read_bytes()) == digest, name
    assert meta["registry"] == crlf(BENCH / "registry.json")
    assert reg["order_sha256"] == crlf(BENCH / "run_order.json")
    assert reg["gate_sha256"] == crlf(GATE / "gate.json")
    gate = read(GATE / "gate.json")
    assert len(gate) == 24 and {r["cell"] for r in gate} == {f"{c}_{m}_{h}" for c,m,h in GRID}
    assert all(r["exact"] and r["status"] == "OK" and r["epoch_at"] == 100
               and r["hops_ok"] == r["hops_checked"] == 200 for r in gate)
    streams = meta["streams"]
    units = streams["units"]
    assert streams == read(SIM / "test_streams_manifest.json")
    assert streams["models"] == reg["locks"]["models"]
    assert units == sorted(set(units), key=int) and len(units) == reg["units"] == 30
    order = [[*cell, i] for cell in GRID for i in range(30)]
    random.Random(20261209).shuffle(order)
    assert reg["order_seed"] == 20261209
    assert read(BENCH / "run_order.json") == dict(seed=20261209, order=order)
    expected = [f"{c}_{m}_{h}_{units[i]} OK" for c,m,h,i in order]
    log = [s.strip() for s in (SIM / "run.log").read_text(encoding="utf-8-sig").splitlines()]
    print("Log position differences", sum(a != b for a,b in zip(log, expected)))
    assert log == expected
    board = read(SIM / "board_streams_manifest.json")
    assert set(board["files"]) == {f"{m}/{u}.npy" for m in MODELS for u in board["units"]}
    print("Board manifest", len(set(board["units"])), len(board["files"]))
    return streams


def measure(hashes, streams):
    medians, pooled, sizes = {}, {}, []
    print("model hop config warm-L2 dmem scratch imem stack unique-L2-traces")
    for c,m,h in GRID:
        cycles, traffic, peaks = [], [], []
        for u in streams["units"]:
            name = f"{c}_{m}_{h}_{u}.json"
            data = (RAW / name).read_bytes()
            assert sha(data) == hashes.pop(name), name
            r = json.loads(data)
            assert (r["config"], r["model"], r["hop"], str(r["unit"])) == (c,m,h,u)
            assert r["stream_sha256"] == streams["files"][f"{m}/{u}.npy"]
            assert r["evidence_class"] == "SIM" and r["status"] == "OK" and not r["errors"]
            assert r["exact"] is True and r["epoch_at"] is None
            assert r["hops_ok"] == r["hops_checked"] == len(r["l2"]) == len(r["lab11"]) == 5000//h
            assert min(r["l2"]) > 0 and r["budget"]["model_capacity"] == 18432
            sizes.append(r["budget"]["model_total"])
            cycles.append(r["l2"])
            for hop in r["lab11"][3:]:
                b = hop["bytes"]
                traffic.append([b[k]["read"] + b[k]["written"] for k in ("dmem","scratch")]
                               + [b["imem"]["read"]])
                peaks.append(hop["stack_peak_bytes"])
        warm = np.array(cycles)[:, 3:]
        medians[c,m,h] = np.median(warm, axis=1)
        pooled[c,m,h] = np.median(warm)
        print(m,h,c,pooled[c,m,h],*np.median(traffic, axis=0),max(peaks),
              len(set(map(tuple, cycles))))
    assert not hashes
    print("Max model bytes", max(sizes))
    return medians, pooled


def decisions(medians, pooled):
    # One bootstrap index selects a whole paired unit, never an individual hop.
    indices = np.random.default_rng(20261203).integers(30, size=(2000,30))
    results, means, verdicts = {}, {}, {}
    for base,row,threshold in [("B6","G10b-R",2.), ("B7","G10b-J",1.2)]:
        ratios = []
        for m,h in itertools.product(MODELS,HOPS):
            x = medians[base,m,h] / medians["B10",m,h]
            est = np.median(x)
            draws = np.median(x[indices], axis=1)
            lo,hi = np.percentile(draws, [2.5,97.5])
            results[base,m,h] = [est,lo,hi]
            ratios.append(est)
            print(base,m,h,est,lo,hi,"distinct",len(set(x)))
            if (m,h) == ("ecg5_flat",32):
                print("range", x.min(), x.max(), "units at median", sum(x == est),
                      "draws at median", sum(draws == est))
                # Exactness and all 30 pairs required above before issuing any verdict.
                if base == "B7" and lo < threshold < hi:
                    verdict = "INDETERMINATE"
                elif est >= max(1.05,threshold) and lo > 1:
                    verdict = "SUPPORTED"
                else:
                    verdict = "NOT_SUPPORTED"
                verdicts[row] = verdict
        means[base] = statistics.geometric_mean(ratios)
    print(means, verdicts, "G10b-X open, no board observations")
    # Only now compare against the archived analysis.
    s = read(SIM / "summary.json")
    assert not s["failures"] and s["lab11_records"] == 720 and s["board"] == "NOT_RUN"
    assert {k:v["verdict"] for k,v in s["rows"].items()} == verdicts
    for row, base in [("G10b-R", "B6"), ("G10b-J", "B7")]:
        pair = s["rows"][row]["pair"]
        assert pair in s["pairs"]
        assert (pair["base"], pair["model"], pair["hop"]) == (base, MODELS[0], 32)
    for base,value in means.items():
        np.testing.assert_allclose(s["geometric_means"][base], value, rtol=1e-12)
    for p in s["pairs"]:
        key = p["base"],p["model"],p["hop"]
        assert p["n_ok"] == 30 and p["cand"] == "B10"
        np.testing.assert_allclose(results.pop(key), [p["median"],*p["ci95"]], rtol=1e-12)
    for t in s["tails"]:
        assert pooled.pop((t["config"],t["model"],t["hop"])) == t["median"]
    assert not pooled and not results


def accuracy():
    meta = read(ACC / "meta.json")
    assert sha((ACC / "accuracy.json").read_bytes()) == meta["accuracy_sha256"]
    assert read(BENCH / "registry.json")["locks"]["models"] == meta["models_sha256"]
    a = read(ACC / "accuracy.json")
    print("FP32 and patient CI are transcribed only. No FP32 matrix or patient groups.")
    for m in MODELS:
        r = a["models"][m]
        cm = np.array(r["confusion_matrix"])
        assert cm.shape == (5,5) and cm.min() >= 0 and cm.sum() == r["windows"]
        actual, predicted = cm.sum(axis=1), cm.sum(axis=0)
        acc = cm.trace()/cm.sum()
        f1 = np.mean(2*cm.diagonal()/(actual+predicted))
        fp = r["fp32_acc"]
        delta = 100*(acc-fp)
        ci = 100*np.array(r["int8_acc_ci95_patient_bootstrap"])
        print(m,cm.trace(),cm.sum(),"HYP true/pred/TP",actual[-1],predicted[-1],cm[-1,-1],
              "FP32%",100*fp,"INT8%",100*acc,"pp",delta,"macro-F1",f1,"CI%",ci)
        assert r["bootstrap"] == dict(draws=2000,seed=20261203,unit="patient")
        np.testing.assert_allclose([acc,f1,delta],
            [r["int8_acc"],r["int8_macro_f1"],r["int8_minus_fp32_pp"]], rtol=1e-12)


if __name__ == "__main__":
    hashes = verify()
    streams = provenance()
    decisions(*measure(hashes, streams))
    accuracy()
