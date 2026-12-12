"""Synthetic tests for the P3 SRAM comparison command."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from compare_liberty import main


LIBERTY = r"""
library (synthetic) {
    time_unit : "1ps";
    capacitive_load_unit (1, pF);
    lu_table_template (delay) {
        variable_1 : total_output_net_capacitance;
        variable_2 : input_net_transition;
        index_1 ("0.003, 0.007");
        index_2 ("10, 40");
    }
    cell (sky130_sram_2kbyte_1rw1r_32x512_8) {
        bus (dout0) {
            pin (dout0[31:0]) {
                timing () {
                    related_pin : "clk1";
                    cell_rise (delay) { values ("1, 1", "1, 1"); }
                    cell_fall (delay) { values ("1, 1", "1, 1"); }
                }
                timing () {
                    related_pin : "clk0";
                    timing_type : falling_edge;
                    cell_rise (delay) {
                        values ("150, 210", \
                                "230, 320");
                    }
                    cell_fall (delay) {
                        index_2 ("20, 80");
                        values ("300, 500", "500, 700");
                    }
                }
            }
        }
    }
}
"""


class CompareLibertyTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temporary.cleanup)
        self.run_dir = Path(temporary.name)
        self.liberty = self.run_dir / "synthetic.lib"
        self.liberty.write_text(LIBERTY, encoding="utf-8")
        self.meas = self.run_dir / "meas.txt"
        self.out = self.run_dir / "out.json"
        (self.run_dir / "tb.cir").write_text(
            "Vclk0 clk0 0 PULSE(0 1.8 10.0n 0.05n 0.05n 9.95n 20.0n)\n",
            encoding="utf-8",
        )
        self.lines = []
        for cycle, crossing, voltages in (
            (3, "5.058e-08", (1.8, 0.0, 1.8, 0.0)),
            (4, "7.058e-08", (0.0, 1.8, 0.0, 1.8)),
        ):
            for bit, voltage in enumerate(voltages):
                self.lines.extend([
                    f"d_r{cycle}_b{bit} = {crossing} targ= {crossing}",
                    f"v_r{cycle}_b{bit} = {voltage}",
                ])

    def run_compare(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main([str(self.run_dir), str(self.liberty), str(self.out)])
        self.assertTrue(self.out.is_file(), stderr.getvalue())
        report = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(stdout.getvalue()), report)
        self.assertIn("Overall read values", stderr.getvalue())
        return status, report

    def test_delay_tables_and_read_values(self):
        self.meas.write_text("\n".join(self.lines), encoding="utf-8")
        status, report = self.run_compare()
        self.assertEqual(status, 0)
        self.assertEqual(report["overall"]["read_values_passed"], 8)
        self.assertTrue(report["overall"]["clock_edge_mismatch"])
        first, second = report["reads"][:2]
        self.assertAlmostEqual(first["measured_delay_ns"], 0.58)
        self.assertAlmostEqual(first["liberty_delay_ns"], 0.29)
        self.assertAlmostEqual(first["ratio"], 2.0)
        self.assertTrue(first["liberty_extrapolated"])
        self.assertAlmostEqual(second["liberty_delay_ns"], 0.5)
        self.assertFalse(second["liberty_extrapolated"])
        self.assertEqual(report["reads"][4]["clk0_rise_ns"], 70.0)
        self.assertEqual(report["reads"][4]["liberty_table"], "cell_fall")

    def test_missing_failed_and_out_of_range_voltage(self):
        self.lines[0] = "d_r3_b0 failed"
        self.lines[1] = "v_r3_b0 = 1.62"
        self.lines[3] = "v_r3_b1 = 0.18"
        del self.lines[4]
        self.meas.write_text("\n".join(self.lines), encoding="utf-8")
        status, report = self.run_compare()
        self.assertEqual(status, 1)
        self.assertEqual(report["overall"]["unavailable_measurements"], {
            "d_r3_b0": "failed or invalid",
            "d_r3_b2": "missing",
        })
        self.assertEqual(report["overall"]["read_values_failed"], 2)
        self.assertIsNone(report["reads"][0]["measured_delay_ns"])
        self.assertIsNone(report["reads"][0]["ratio"])

    def test_absent_measurement_file(self):
        status, report = self.run_compare()
        self.assertEqual(status, 1)
        self.assertEqual(len(report["overall"]["unavailable_measurements"]), 16)
        self.assertEqual(report["overall"]["read_values_unavailable"], 8)


if __name__ == "__main__":
    unittest.main()
