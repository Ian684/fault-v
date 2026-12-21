import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("rc", Path(__file__).with_name("rc_cec.py"))
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)


def tiny():
    # Two-bit counter with a registered one-bit product.
    ports = {n: dict(bits=[i], direction=d) for n, i, d in
             [("clk", 2, "input"), ("factor", 3, "input"), ("out", 6, "output")]}
    names = {n: dict(bits=[i], hide_name=0) for i, n in enumerate(["lo", "hi", "product"], 4)}
    cells = {}

    def add(y, kind, **pins):
        cells[str(y)] = dict(type="$_"+kind+"_", connections={k: [v] for k, v in pins.items()})

    add(4, "DFF_P", D=7, Q=4, C=2)
    add(5, "DFF_P", D=12, Q=5, C=2)
    add(6, "DFF_P", D=13, Q=6, C=2)
    add(7, "NOT", A=4, Y=7)
    add(8, "NOT", A=5, Y=8)
    add(9, "AND", A=4, B=5, Y=9)
    add(10, "AND", A=7, B=8, Y=10)
    add(11, "NOT", A=9, Y=11)
    add(14, "NOT", A=10, Y=14)
    add(12, "AND", A=11, B=14, Y=12)
    add(13, "AND", A=4, B=3, Y=13)
    return rc.Circuit(dict(ports=ports, netnames=names, cells=cells))


class TestRC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)

    def test_good_and_flip(self):
        a, b = tiny(), tiny()
        self.assertTrue(rc.compare(a, b))
        self.assertEqual(json.loads(Path("counts.json").read_text())["PROVED"], 4)
        b.logic[15] = ("$_NOT_", {"A": 13})
        b.ff[6][1]["D"] = 15
        self.assertFalse(rc.compare(a, b))
        self.assertEqual(json.loads(Path("counts.json").read_text())["FAIL"], 1)

    def test_rename_and_clock(self):
        a, b = tiny(), tiny()
        b.names[5] = {"renamed"}
        b.ff[4][1]["C"] = 3
        self.assertFalse(rc.compare(a, b))
        self.assertIn("renamed", Path("unmatched_gate.txt").read_text())
        self.assertEqual(len(Path("unmatched_gold.txt").read_text().splitlines()), 2)

    def test_timeout(self):
        a, b = tiny(), tiny()
        b.ff[6][1]["D"] = 3
        with patch.object(rc.subprocess, "run", side_effect=rc.subprocess.TimeoutExpired("abc", 1)) as run:
            self.assertFalse(rc.compare(a, b))
            self.assertEqual(run.call_count, 2)
        self.assertEqual(json.loads(Path("counts.json").read_text())["TIMEOUT"], 1)

    def test_control(self):
        driver = "sky130_fd_sc_hd__buf_1 _100780_ (\n    .A(_043356_),\n    .X(_004519_)\n  );"
        self.assertIn(".Y(_004519_)", rc.flip_driver(driver))
        a, b = tiny(), tiny()
        a.names[4] = b.names[4] = {"boot_error"}
        b.instances[4] = rc.TARGET
        b.ff[4][1]["D"] = 4
        a.names[5] = {rc.PRIVATE[rc.RENAME]}
        b.instances[5] = rc.RENAME
        self.assertTrue(rc.compare(a, b, control=True))
        self.assertIn("renamed_control", Path("unmatched_gate.txt").read_text())
        self.assertEqual(json.loads(Path("counts.json").read_text())["status"], "CONTROL_DETECTED")

    @unittest.skipUnless(shutil.which("yosys-abc"), "needs ABC")
    def test_solver(self):
        g = rc.AIG()
        x, y, z = map(g.input, "xyz")
        lhs = g.both(g.both(x, y), z)
        rhs = g.both(x, g.both(y, z))
        self.assertEqual(rc.prove(g, g.xor(lhs, rhs), "good")[0], "PROVED")
        self.assertEqual(rc.prove(g, g.xor(lhs, x), "bad")[0], "FAIL")
        self.assertEqual(json.loads(Path("bad.json").read_text())["x"], 1)
        self.assertEqual(rc.prove(g, g.xor(lhs, rhs), "retry", (0, 10))[0], "PROVED")

    @unittest.skipUnless(shutil.which("yosys") and shutil.which("yosys-abc"), "needs image")
    def test_synthesis(self):
        Path("tiny.v").write_text("""
module tiny(input clk, en, reset_n, input [2:0] a, output reg [2:0] count,
            output reg [5:0] product);
always @(posedge clk or negedge reset_n)
 if (!reset_n) count <= 7; else if (en) count <= count + 1;
always @(posedge clk) product <= a * count;
endmodule
""")
        def build(side, opts):
            return rc.prepare(side, f"read_verilog tiny.v\nsynth -flatten -top tiny {opts}\n", "tiny")
        self.assertTrue(rc.compare(build("a", "-noabc"), build("b", "")))
