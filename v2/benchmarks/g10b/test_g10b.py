import os
import subprocess
import tempfile
import unittest
import warnings
from unittest.mock import patch
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b import analyze, gate, make_streams, runner
from g10b.common import REG, ROOT, cells, order, read, locks
from g10b.session import exact


class Harness(unittest.TestCase):
    def test_seal(self):
        for split in ("board", "test"):
            with patch.dict(os.environ, FAULTV2_UNSEAL_TEST="1"), self.assertRaisesRegex(SystemExit, "sealed"):
                make_streams.build(split)

    def test_tune(self):
        make_streams.build("tune")
        reg = read(REG)
        for m in reg["models"]:
            x = np.load(ROOT / "tune" / f"{m}.npy", allow_pickle=False)
            self.assertEqual(x.shape, (52224,))
            self.assertTrue(np.all((x >= -128) & (x <= 127)))
        self.assertEqual(len(order(reg)["order"]), 720)
        self.assertIn("analyze.py", locks(reg)["harness"])

    def test_patients(self):
        rows = [dict(patient=i//2, ecg_id=i) for i in reversed(range(64))]
        self.assertEqual([r["ecg_id"] for r in make_streams.patients(rows)], list(range(0, 60, 2)))

    def test_gate(self):
        key = "B7", "m", 32, "gate"
        r = dict(config="B7", model="m", hop=32, unit="gate", status="OK", exact=True,
                 hops_checked=200, hops_ok=200, epoch_at=100, l2=[1]*200)
        self.assertTrue(exact(r, key, 200, 100))
        for change in (dict(epoch_at=None), dict(hops_ok=199), dict(exact=False), dict(status="TIMEOUT")):
            self.assertFalse(exact(r | change, key, 200, 100))

    def test_gate_inventory(self):
        # A stale summary must never authorize a missing cell or failed rerun.
        reg = read(REG)
        manifest = dict(files={m: "synthetic" for m in reg["models"]})
        def fake(out, reg, key, stream):
            c, m, h, u = key
            r = dict(config=c, model=m, hop=h, unit=u, status="OK", exact=True, l2=[1]*200,
                     hops_checked=200, hops_ok=200, epoch_at=100, stream_sha256="synthetic")
            gate.save(out / f"{c}_{m}_{h}_gate.json", r)
            return r
        with (tempfile.TemporaryDirectory() as d, patch.object(gate, "start"),
              patch.object(gate, "check_streams", return_value=manifest), patch.object(gate, "run", fake)):
            out = Path(d)
            gate.save(out / "meta.json", {})
            gate.gate(out, reg)
            self.assertEqual(len(read(out / "gate.json")), 24)
            gate.gate(out, reg, verify=True)
            path = out / "B6_ecg5_gap_256_gate.json"
            gate.save(path, read(path) | dict(status="MISMATCH"))
            with self.assertRaises(SystemExit):
                gate.gate(out, reg, verify=True)

    def test_analysis(self):
        reg = read(REG)
        reg.update(models=["ecg5_flat"], hops=[32])
        units = list(map(str, range(30)))
        runs = {}
        for c, m, h in cells(reg):
            for u in units:
                cycles = {"B6": 200, "B7": 120, "B10": 100}[c]
                runs[c, m, h, u] = dict(config=c, model=m, hop=h, unit=u, status="OK", exact=True,
                                        hops_checked=156, hops_ok=156, l2=[1]*3+[cycles]*153)
        def results():
            return analyze.report(reg, units, runs)["rows"]
        rows = results()
        self.assertEqual(rows["G10b-R"]["pair"]["ci95"], [2, 2])
        self.assertEqual(rows["G10b-J"]["pair"]["median"], 1.2)
        self.assertEqual([r["verdict"] for r in rows.values()], ["SUPPORTED"]*2)
        for u in units:
            runs["B7", m, h, u]["l2"] = [110 if int(u) < 15 else 140]*156
        self.assertEqual(results()["G10b-J"]["verdict"], "INDETERMINATE")
        for u in units:
            runs["B7", m, h, u]["l2"] = [104]*156
        self.assertFalse(results()["G10b-J"]["pair"]["improvement"])
        runs["B10", m, h, "0"]["exact"] = False
        del runs["B6", m, h, "1"]
        self.assertEqual(results()["G10b-R"]["pair"]["n_ok"], 28)
        self.assertEqual(results()["G10b-R"]["verdict"], "NOT_SUPPORTED")

    def test_default_bypass(self):
        # Compare the actual G10 JSON writer on the same synthetic trace,
        # directly and via worker(). No child process is allowed to start.
        g = runner.run_g10
        ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            base = Path(d)
            work = base / "work_g10_B10_fake_32_u"
            (work / "compiled").mkdir(parents=True)
            (work / "compiled/manifest.json").write_text('{"K":1,"budget":{}}')
            (work / "soc_args.txt").write_text("0 " * 9)
            (base / "fake.json").write_text('{"fc1":{}}')
            np.save(base / "x.npy", np.zeros(32))
            words = [0xf3000000, 0xf2000000, 42, 0, 0xf4000000, 5, 1]
            (work / "soc.log").write_text("".join(f"OUT {i} {v:08x}\n" for i, v in enumerate(words)))
            path = base / "raw.json"
            argv = ["runner", "B10", str(base / "fake.json"), "32", str(base / "x.npy"), "1", str(path)]
            with (warnings.catch_warnings(), patch.object(sys, "argv", argv), patch.object(g, "SOC", d),
                  patch.object(g, "Oracle") as oracle, patch.object(runner, "instrument", side_effect=AssertionError),
                  patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=""))):
                warnings.filterwarnings("ignore", category=ResourceWarning, module="g10.run_g10|run_soc")
                oracle.return_value.window.return_value = dict(cls=0, logits=[42])
                g.main()
                self.assertEqual(read(path)["status"], "OK")
                expected = path.read_bytes()
                path.write_bytes(b"")
                argv.insert(1, d)
                runner.worker()
                self.assertEqual(path.read_bytes(), expected)

    def test_lab(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            work = Path(d)
            fake = subprocess.CompletedProcess([], 0, stdout="10003c00 B __bss_end\n")
            with patch.object(runner.Isolated, "work", work, create=True), patch.object(subprocess, "run", return_value=fake):
                runner.Isolated.run(["wsl"])
            tb = Path(runner.instrument(work, runner.run_g10.run_soc.rtl_files())[-1]).read_text()
            self.assertIn("STACK_WORD = 3840", tb)
            self.assertEqual(tb.count("LAB_HOP"), 1)
        log = "LAB_JOB 3 5\nLAB_HOP 4 8 2 4 0 12\nLAB_HOP 8 12 2 4 4 16"
        trace = runner.parse(log, [1, 0])
        self.assertEqual(trace[0]["l1"], [[3, 5]])
        self.assertEqual(trace[1]["bytes"]["dmem"], dict(read=4, written=0))
        with self.assertRaises(ValueError):
            runner.parse(log, [1, 1])


if __name__ == "__main__":
    unittest.main()
