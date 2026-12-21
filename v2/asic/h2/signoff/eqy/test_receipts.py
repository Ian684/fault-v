"""Audit the latest evidence for each case, including open results."""
from collections import Counter
import json
from pathlib import Path
import unittest


class TestReceipts(unittest.TestCase):
    def receipt(self, case):
        runs = Path(__file__).resolve().parents[4] / "evidence/runs"
        folder = max(runs.glob(f"p1_eqy_{case}_20*/"))
        meta = json.loads((folder / "meta.json").read_text())
        result = json.loads((folder / "summary.json").read_text())
        self.assertEqual(meta["command"][-1], case)
        self.assertEqual(len(meta["commit"]), 40)
        self.assertIn("dirty", meta)
        self.assertIn("da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c",
                      meta["input_sha256"].values())
        self.assertEqual(Counter(result["partitions"].values()), result["counts"])
        return result

    def test_route(self):
        route = self.receipt("route")
        self.assertEqual(route["matched"], 22088)
        self.assertEqual(route["gold_unmatched"] + route["gate_unmatched"], 0)
        self.assertEqual(len(route["partitions"]), 178)
        self.assertTrue(all(v.endswith("_PASS") for v in route["partitions"].values()))

    def test_rtl_accounting(self):
        for case, n, matched, unmatched in (("rtl", 832, 8437, 11551), ("state", 276, 14793, 0)):
            with self.subTest(case=case):
                data = self.receipt(case)
                self.assertEqual(len(data["partitions"]), n)
                self.assertEqual(data["matched"], matched)
                self.assertEqual(data["gold_unmatched"], unmatched)
                self.assertEqual(data["gate_unmatched"], 0)
                self.assertLessEqual(set(data["counts"]), {"SBY_PASS", "SBY_FAIL", "SBY_TIMEOUT"})

    def test_controls(self):
        for case in ("rtl", "route", "state"):
            with self.subTest(case=case):
                control = self.receipt(case + "_bad")["partitions"]
                target = "next3430" if case == "state" else "boot_error"
                self.assertEqual(list(control), ["fault_v_asic_top." + target])
                key, = control
                self.assertTrue(control[key].endswith("_FAIL"))
                self.assertTrue(self.receipt(case)["partitions"][key].endswith("_PASS"))
