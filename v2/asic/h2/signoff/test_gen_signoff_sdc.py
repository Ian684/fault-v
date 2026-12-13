"""Offline CLI tests for synchronizer discovery on synthetic flat netlists."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).with_name('gen_signoff_sdc.py')
NETLIST = """
module top (reset_n, uart_rx, gpio_in);
  input reset_n, uart_rx;
  input [1:0] gpio_in;
  sky130_fd_sc_hd__buf_2 reset_buf (.A(reset_n), .X(reset_b));
  sky130_fd_sc_hd__dfstp_1 r0 (.D(seed), .Q(rq0), .SET_B(reset_b));
  sky130_fd_sc_hd__dfstp_1 r1 (.D(rq0), .Q(rq1), .SET_B(reset_b));
  sky130_fd_sc_hd__dfstp_1 r2 (.D(rq1), .Q(rq2), .SET_B(reset_b));
  sky130_fd_sc_hd__buf_2 uart_buf (.A(uart_rx), .X(uart_d));
  sky130_fd_sc_hd__dfrtp_1 u0 (.D(uart_d), .Q(uq));
  sky130_fd_sc_hd__dfrtp_1 u1 (.D(uq), .Q(uout));
  sky130_fd_sc_hd__dfrtp_1 g0 (.D(gpio_in[0]), .Q(gq0));
  sky130_fd_sc_hd__dfrtp_1 g1 (.D(gq0), .Q(gout0));
  sky130_fd_sc_hd__dfrtp_1 g2 (.D(gpio_in[1]), .Q(gq1));
  sky130_fd_sc_hd__dfrtp_1 g3 (.D(gq1), .Q(gout1));
endmodule
"""


class SynchronizerDiscoveryTest(unittest.TestCase):
    def run_walker(self, netlist, error=None):
        with tempfile.TemporaryDirectory(dir=SCRIPT.parent) as tmp:
            source = Path(tmp) / 'top.v'
            out = Path(tmp) / 'sdc'
            source.write_text(netlist, encoding='ascii')
            with patch.object(sys, 'argv', [str(SCRIPT), str(source), str(out)]), redirect_stdout(io.StringIO()):
                if error:
                    with self.assertRaisesRegex(AssertionError, error):
                        runpy.run_path(str(SCRIPT), run_name='__main__')
                    self.assertFalse(out.exists())
                else:
                    runpy.run_path(str(SCRIPT), run_name='__main__')
                    return json.loads((out / 'endpoints.json').read_text())

    def test_distinct_endpoints(self):
        result = self.run_walker(NETLIST.replace('endmodule', '''
  // assign ignored = uart_rx;
  assign unrelated = other_bit;
endmodule'''))
        self.assertEqual(result['reset_chain'], ['r0', 'r1', 'r2'])
        self.assertEqual({port: (stages['first'], stages['second'])
                          for port, stages in result['inputs'].items()},
                         {'uart_rx': ('u0', 'u1'), 'gpio_in[0]': ('g0', 'g1'), 'gpio_in[1]': ('g2', 'g3')})

    def test_shared_endpoints(self):
        netlist = NETLIST.replace('buf_2 uart_buf (.A(uart_rx)', 'and2_1 uart_buf (.A(uart_rx), .B(gpio_in[0])')
        netlist = netlist.replace('  sky130_fd_sc_hd__dfrtp_1 g0 (.D(gpio_in[0]), .Q(gq0));\n', '')
        self.run_walker(netlist, 'Shared synchronizer endpoint u0')

    def test_reset_fork(self):
        self.run_walker(NETLIST.replace('r2 (.D(rq1)', 'r2 (.D(rq0)'), 'Reset synchronizer fork at r0/Q')
        self.run_walker(NETLIST.replace('endmodule', '''
  sky130_fd_sc_hd__dfrtp_1 hidden (.D(reset_n), .Q(hidden_q));
endmodule'''), 'Reset assertion net reset_n has unexpected loads')

    def test_reset_clkbuf_hop(self):
        netlist = NETLIST.replace('buf_2 reset_buf (.A(reset_n), .X(reset_b))', 'buf_2 reset_buf (.A(reset_n), .X(reset_w))')
        netlist = netlist.replace('endmodule', '''
  sky130_fd_sc_hd__clkbuf_4 wire1 (.A(reset_w), .X(reset_b));
endmodule''')
        self.assertEqual(self.run_walker(netlist)['reset_chain'], ['r0', 'r1', 'r2'])
        self.run_walker(netlist.replace('clkbuf_4 wire1', 'clkinv_4 wire1'), 'Reset assertion net reset_w has unexpected loads')

    def test_reset_hold_hops(self):
        netlist = NETLIST.replace('r1 (.D(rq0)', 'r1 (.D(rq0h)').replace('r2 (.D(rq1)', 'r2 (.D(rq1h)')
        netlist = netlist.replace('endmodule', '''
  sky130_fd_sc_hd__dlygate4sd3_1 hold1 (.A(rq0), .X(rq0h));
  sky130_fd_sc_hd__dlygate4sd3_1 hold2 (.A(rq1), .X(rq1h));
endmodule''')
        self.assertEqual(self.run_walker(netlist)['reset_chain'], ['r0', 'r1', 'r2'])
        forked = netlist.replace('endmodule', '''
  sky130_fd_sc_hd__dfrtp_1 spy (.D(rq0h), .Q(spy_q));
endmodule''')
        self.run_walker(forked, 'Reset synchronizer fork at r0/Q')

    def test_antenna_diodes_ignored(self):
        netlist = NETLIST.replace('endmodule', '''
  sky130_fd_sc_hd__diode_2 ANTENNA_1 (.DIODE(uart_d));
  sky130_fd_sc_hd__diode_2 ANTENNA_2 (.DIODE(rq0));
  sky130_fd_sc_hd__diode_2 ANTENNA_3 (.DIODE(reset_b));
endmodule''')
        self.assertEqual(self.run_walker(netlist)['reset_chain'], ['r0', 'r1', 'r2'])

    def test_alias_load(self):
        for net in ('uart_rx', 'uart_d', 'uq', 'gpio_in [ 0 ]', 'reset_b'):
            with self.subTest(net=net):
                netlist = NETLIST.replace('endmodule', f'''
  assign/* continuous assignment */ aliased = {net};
  sky130_fd_sc_hd__dfrtp_1 hidden (.D(aliased), .Q(hidden_q));
endmodule''')
                self.run_walker(netlist, 'Unsupported alias on synchronizer net')


if __name__ == '__main__':
    unittest.main()
