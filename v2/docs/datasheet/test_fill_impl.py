"""CLI tests with copies of v2/evidence/g9/so2/{verdict.json,metrics/so2{,_sta}.json}."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SO2 = HERE / "fixtures" / "so2"
VERDICT = SO2 / "verdict.json"
POST = SO2 / "so2.json"
STA = SO2 / "so2_sta.json"
ARGS = (VERDICT, "--metrics", POST, "--metrics", STA)


def run_cli(*args, check=True):
    return subprocess.run([sys.executable, HERE / "fill_impl.py", *args],
                          capture_output=True, check=check)


def rows(*args):
    lines = run_cli(*args).stdout.decode("utf-8").splitlines()
    result = {}
    for line in lines[2:]:
        label, value, evidence, path, digest = line.strip("| ").split(" | ")
        source = Path(path.strip("`"))
        if evidence != "ROUTED" or digest != f"`{hashlib.sha256(source.read_bytes()).hexdigest()}`":
            raise AssertionError(line)
        result[label] = (value, source)
    return result


class FillTests(unittest.TestCase):
    def test_so2(self):
        sheet = (HERE / "H2_DATASHEET.md").read_text(encoding="utf-8")
        table = rows(*ARGS)
        for corner, rc in (("nom", "nominal"), ("min", "min"), ("max", "max")):
            suffix = f" · {corner}_tt_025C_1v80"
            setup, hold = [table[k + " WS (ns)" + suffix][0] for k in ("Setup", "Hold")]
            self.assertIn(f"| {rc} | 40 ns | raw | {setup} | {hold} | Layout |", sheet)
            for kind in ("slew", "cap", "fanout"):
                self.assertEqual(table[f"Max {kind} violations" + suffix], ("0", VERDICT))
        for key, value in (("Core area (mm²)", "8.545"), ("Standard-cell area (mm²)", "0.888"),
                           ("Standard cells", "122,470"), ("Fillers", "194,777"),
                           ("Antenna diodes", "3,940"), ("Macros", "18")):
            self.assertEqual(table[key], (value, POST))
            self.assertIn(value, sheet)
        self.assertEqual(table["Instance utilisation (fraction)"], ("0.703295", POST))
        self.assertEqual(table["Sequential cells"], ("7,292", POST))
        self.assertEqual(table["Flops"][0], "not available")
        self.assertEqual(table["Worst static IR drop (mV)"], ("0.585", VERDICT))
        self.assertIn("0.585 mV", sheet)
        for key in ("KLayout DRC errors", "LVS errors", "Antenna violations", "BEOL fill DRC items"):
            self.assertEqual(table[key], ("0", VERDICT))
        self.assertEqual(table["LVS negative-control errors"], ("43", VERDICT))
        self.assertEqual(table["BEOL fill DRC categories"], ("155", VERDICT))
        self.assertEqual(table["Sliding density"], ("PASS", VERDICT))
        # G09 §2 STA estimate, distinct from the datasheet's active SAIF power.
        self.assertEqual(table["Total power estimate (mW)"], ("41.1", STA))

    def test_missing_and_state(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state.json"
            state.write_text(json.dumps({"metrics": {"design__instance__count__flops": 123,
                                                      "timing__hold__ws__corner:extra": -0.0001,
                                                      "design__lvs_error__count": 99}}))
            table = rows(VERDICT, "--state", state)
            self.assertEqual(table["Flops"], ("123", state))
            self.assertEqual(table["LVS errors"], ("0", VERDICT))
            self.assertEqual(table["Setup WS (ns) · extra"][0], "not available")
            self.assertEqual(table["Hold WS (ns) · extra"][0], "-0.0001")
            self.assertEqual(table["Core area (mm²)"][0], "not available")
            self.assertEqual(table["Total power estimate (mW)"][0], "not available")

    def test_write(self):
        begin, end = b"<!-- IMPL:BEGIN -->", b"<!-- IMPL:END -->"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "copy.md"
            original = (HERE / "H2C_DATASHEET.md").read_bytes().replace(b"\r\n", b"\n")
            table = run_cli(*ARGS).stdout
            for nl in (b"\n", b"\r\n"):
                target.write_bytes(original.replace(b"\n", nl))
                prefix, _, rest = target.read_bytes().partition(begin)
                suffix = rest.partition(end)[2]
                expected = prefix + begin + nl * 2 + table.replace(b"\n", nl) + nl + end + suffix
                for _ in range(2):
                    run_cli(*ARGS, "--write", target)
                    self.assertEqual(target.read_bytes(), expected)
            for broken in (begin, end + begin, begin + begin + end):
                target.write_bytes(broken)
                self.assertNotEqual(run_cli(*ARGS, "--write", target, check=False).returncode, 0)
                self.assertEqual(target.read_bytes(), broken)


if __name__ == "__main__":
    unittest.main()
