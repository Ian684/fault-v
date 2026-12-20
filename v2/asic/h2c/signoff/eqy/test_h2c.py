"""Synthetic OpenROAD inputs only. Never invoke the proof tools."""
import json
from pathlib import Path
import tempfile
import unittest

from . import driver


def net(scan):
    ports = """clk reset_n uart_rx gpio_in uart_tx running boot_error trap_seen gpio_out
debug_status fault_pc fault_addr trap_cause wbs_cyc_i wbs_stb_i wbs_we_i wbs_sel_i
wbs_adr_i wbs_dat_i wbs_ack_o wbs_dat_o""".split()
    inputs = ["scan_enable_0"] + [f"scan_in_{i}" for i in range(8)] if scan else []
    outputs = [f"scan_out_{i}" for i in range(8)] if scan else []
    header = ",\n ".join(ports + inputs + outputs)
    return (f"module fault_v_h2c_top({header});\n output boot_error;\n" +
            "".join(f" input {p};\n" for p in inputs) +
            "".join(f" output {p};\n" for p in outputs) +
            " sky130_fd_sc_hd__diode_2 d (.DIODE(boot_error));\n"
            " sky130_fd_sc_hd__buf_2 b (.A(uart_rx),\n    .X(boot_error));\n"
            " assign running = boot_error;\nendmodule\n")


class TestCases(unittest.TestCase):
    def test_generation(self):
        for scan in (False, True):
            with self.subTest(scan=scan), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / "ppa/h2c/h2c_c4j/signoff/so9/fault_v_h2c_top.nl.v"
                source.parent.mkdir(parents=True)
                source.write_text(net(scan))
                cases = []
                for case in ("h2c_rtl", "h2c_rtl_bad"):
                    out = root / case
                    out.mkdir()
                    driver.generate(out, case, source, ["fault_v_h2c_top.sv", "blackbox.v"],
                                    "tt.lib", "blackbox.v", "slang.so")
                    cases.append({p.name: p.read_text() for p in out.iterdir()})
                good, bad = cases
                script = good["equiv.ys"]
                self.assertIn(f"gate.v prepared from {source}", script)
                self.assertIn("read_slang --top fault_v_h2c_top ", script)
                self.assertIn("read_verilog blackbox.v gate.v\nhierarchy -check -top fault_v_h2c_top", script)
                self.assertEqual(script.count("select -assert-count 18 t:sky130_sram*"), 2)
                self.assertIn("select -set boot_cmp equiv/w:boot_error %ci1 equiv/t:$equiv %i", script)
                gate = good["gate.v"]
                self.assertNotIn("scan_", gate.split(";")[0])
                self.assertNotIn("diode_2", gate)
                self.assertIn(".X(eqy_boot_internal)", gate)
                self.assertIn("assign running = eqy_boot_internal;", gate)
                self.assertEqual(json.loads(good["counts.json"])["scan"], scan)
                if scan:
                    for p in ["scan_enable_0"] + [f"scan_in_{i}" for i in range(8)]:
                        self.assertEqual(gate.count(f"assign {p} = 1'b0;"), 1)
                    for i in range(8):
                        self.assertIn(f"wire scan_out_{i};", gate)
                    self.assertNotRegex(gate, r"(input|output) scan_")
                else:
                    self.assertNotIn("scan_", gate)
                original = "assign boot_error = eqy_boot_internal;"
                self.assertEqual(gate.count(original), 1)
                good["gate.v"] = gate.replace(original, "assign boot_error = ~eqy_boot_internal;")
                self.assertEqual(good, bad)
                self.assertEqual(source.read_text(), net(scan))

    def test_interface_drift(self):
        for raw in [net(True).replace("scan_in_2", "test_mode"),
                    net(True).replace("input scan_in_3;", "output scan_in_3;"),
                    net(False).replace("fault_v_h2c_top", "fault_v_asic_top")]:
            with self.assertRaises(ValueError):
                driver.prepare_gate(raw, False)

    def test_control_requires_target_and_completed_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "status_final.txt").write_text(
                "Found 2 $equiv cells in equiv:\n"
                "  Of those cells 1 are proven and 1 are unproven.\n"
                "  Unproven $equiv $auto$equiv_make.cc:257:find_same_wires$1: "
                "\\u_loader.boot_error_gold \\_123817_.IQ_gate\n")
            final, target = driver.status("final", folder)
        other = [("$unrelated", r"\boot_error_gold", r"\boot_error_gate")]

        def check(*args):
            return driver.evaluate(*args, comparator="equiv/$auto$equiv_make.cc:257:find_same_wires$1")

        self.assertEqual(check("h2c_rtl_bad", 0, final, target)[0], "CONTROL_DETECTED")
        self.assertEqual(check("h2c_rtl_bad", 0, final, other)[0], "CONTROL_MISSED")
        self.assertEqual(check("h2c_rtl_bad", 1, final, target)[0], "ERROR")
        self.assertEqual(check("h2c_rtl", 0, final, target)[0], "OPEN")
        self.assertEqual(check("h2c_rtl", 0, dict(total=2, proven=2, unproven=0), [])[0], "PASS")
