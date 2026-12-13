"""Host-only fixtures for H2 inventory and repair policy."""
import tempfile
import unittest
from pathlib import Path

from rc_inventory_h2 import CORNERS, inventory
from rc_plan_h2 import HD, maxcaps, plan, tcl

NETLIST = f"""
{HD}buf_1 driver (.A(in), .X(n));
{HD}clkbuf_8 root (.A(clk), .X(clknet_1_0_0_clk));
{HD}diode_2 ant (.DIODE(clknet_1_0_0_clk));
sky130_sram_2kbyte_1rw1r_32x512_8 \\banks[0].u_sram
    (.din0({{a,b}}), .dout0({{q1,q0}}));
""" + ''.join(f'{HD}dfxtp_1 ff{i} (.CLK(clknet_1_0_0_clk), .D(n), .Q(out{i}));\n'
              for i in range(12))

CAPS = maxcaps(''.join(f'cell ("{HD}{name}") {{ pin(X) {{ max_capacitance : {v}; }} }}\n'
                       for name, v in [('buf_1', .1), ('buf_2', .2), ('buf_4', .4), ('buf_8', .8),
                                       ('clkbuf_8', .8), ('clkbuf_16', 1.6)]))


class TestRC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sta = Path(tmp.name)
        for corner, slack in zip(CORNERS, (-.167, -.042, -.361)):
            d = self.sta / f'{corner}_tt_025C_1v80'
            d.mkdir()
            (d / 'checks.rpt').write_text("""report_check_types -violators
max slew
ff0/D 1.5 1.8 -0.3 (VIOLATED)
ant/DIODE 1.5 2.54 -1.04 (VIOLATED)
max capacitance
driver/X 0.1 0.17 -0.07 (VIOLATED)
banks[0].u_sram/dout0[1] 0.1 0.3 -0.2 (VIOLATED)
""")
            (d / 'min.rpt').write_text(f"""Startpoint: ff2
Endpoint: ff0 (rising edge-triggered flip-flop)
  1.0 ^ ff0/D ({HD}dfxtp_1)
  1.0 data arrival time
  2.0 ^ ff0/CLK ({HD}dfxtp_1)
  {slack} slack (VIOLATED)
Endpoint: ff1/D
  1.0 slack (MET)
""")
            (d / 'violator_list.rpt').write_text("""[hold reg-reg] ff2/Q -> ff0/D : -0.01
[hold reg-reg] ff2/Q -> banks[0].u_sram/din0[1] : -0.5
[setup reg-reg] ff2/Q -> ff1/D : -0.9
""")
        self.inv = inventory(self.sta, NETLIST)
        self.nets = {r['net']: r for r in self.inv['nets']}
        self.p = plan(self.inv, CAPS)

    def test_diode(self):
        n = self.nets['clknet_1_0_0_clk']
        self.assertEqual(n['sinks'], 13)
        self.assertIn('ant/DIODE', n['loads'])
        self.assertEqual([d['instance'] for d in n['drivers']], ['root'])
        self.assertNotIn('ant', tcl(self.p))

    def test_minimum_drive(self):
        n = self.nets['n']
        self.assertEqual(n['sinks'], 12)
        self.assertEqual(n['worst'], dict(slew=-.3, cap=-.07))
        row = next(r for r in self.p['resize'] if r['net'] == 'n')
        self.assertEqual(row['new'], HD + 'buf_2')
        self.assertAlmostEqual(row['need_maxcap'], .17 * 1.15)
        n['worst_actual']['cap'] = .18
        self.assertEqual(plan(self.inv, CAPS)['resize'][0]['new'], HD + 'buf_4')

    def test_clock(self):
        n = self.nets['clknet_1_0_0_clk']
        n.update(wire_um=1500, slew_ratio=3)
        p = plan(self.inv, CAPS)
        self.assertEqual(p['resize'][1]['new'], HD + 'clkbuf_16')
        self.assertFalse(p['rebuffer'])
        n['drivers'][0]['master'] = HD + 'buf_1'
        self.assertNotIn('root', tcl(plan(self.inv, CAPS)))

    def test_clock_reroute(self):
        n = self.nets['clknet_1_0_0_clk']
        n['drivers'][0]['master'] = HD + 'clkbuf_16'
        p = plan(self.inv, CAPS)
        self.assertEqual([r['net'] for r in p['split']], ['clknet_1_0_0_clk'])
        self.assertFalse(p['reroute'])
        self.assertNotIn('clknet_1_0_0_clk', [r['net'] for r in p['resize']])
        self.assertIn('set rc_split_rows {\n    {{0} {root} {X}}\n}', tcl(p))

    def test_buffer_driver_upsized_not_rebuffered(self):
        n = self.nets['n']
        n['drivers'][0]['master'] = HD + 'buf_4'
        n['wire_um'] = 2400
        p = plan(self.inv, CAPS)
        self.assertFalse(p['rebuffer'])
        self.assertEqual(next(r for r in p['resize'] if r['net'] == 'n')['new'], HD + 'buf_8')

    def test_hold(self):
        h, = self.p['hold']
        self.assertEqual((h['instance'], h['port'], h['new'], h['count']),
                         ('ff0', 'D', HD + 'dlygate4sd3_1', 1))
        self.assertEqual(h['slack'], dict(nom=-.167, min=-.042, max=-.361))
        self.inv['hold'][0]['slack']['max'] = -.401
        self.assertEqual(plan(self.inv, CAPS)['hold'][0]['count'], 2)
        self.inv['hold'][0]['clock'] = True
        self.assertFalse(plan(self.inv, CAPS)['hold'])

    def test_no_macro_edits(self):
        self.assertEqual(self.nets['q1']['drivers'][0]['pin'], 'dout0[1]')
        self.assertNotIn('sram', tcl(self.p))
        self.assertEqual(len(self.p['skipped']), 2)

    def test_rebuffer(self):
        n = self.nets['n']
        n['wire_um'] = 1201
        self.assertEqual(plan(self.inv, CAPS)['rebuffer'][0]['instance'], 'driver')
        n.update(wire_um=20, slew_ratio=9)  # need 1.15*0.1*9 > buf_8 0.8: no size fits
        self.assertEqual(plan(self.inv, CAPS)['rebuffer'][0]['new'], HD + 'buf_4')

    def test_unknown_pin(self):
        with self.assertRaises(KeyError):
            inventory(self.sta, NETLIST.replace('ff0 ', 'other '))


if __name__ == '__main__':
    unittest.main()
