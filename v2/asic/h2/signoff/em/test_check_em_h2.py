import tempfile
import unittest
from pathlib import Path

from check_em_h2 import main

LEF = 'LAYER met1\n  DCCURRENTDENSITY AVERAGE 2.8 ;\nEND met1\nLAYER via\n  DCCURRENTDENSITY AVERAGE 0.29 ;\nEND via\n'
GEO = "MINW ('VPWR', 'met1') 0.48\n"
HEAD = 'Node0 Layer,Node0 X location,Node0 Y location,Node1 Layer,Node1 X location,Node1 Y location,Current\n'


class T(unittest.TestCase):
    def run_case(self, rows):
        d = Path(tempfile.mkdtemp())
        (d / 'a.lef').write_text(LEF); (d / 'g.txt').write_text(GEO); (d / 'em-VPWR.rpt').write_text(HEAD + rows)
        return main([str(d / 'a.lef'), str(d / 'g.txt'), str(d / 'o.json'), str(d / 'em-VPWR.rpt')])

    def test_pass(self):
        self.assertEqual(self.run_case('met1,0,0,met1,1,0,4.4e-05\nmet1,0,0,met2,0,0,5.8e-05\n'), 0)

    def test_negative_control_wire(self):
        # 1.4 mA on a 0.48 um met1 rail exceeds 2.8 mA/um x 0.48 um = 1.344 mA
        self.assertEqual(self.run_case('met1,0,0,met1,1,0,1.4e-03\n'), 1)

    def test_negative_control_via(self):
        self.assertEqual(self.run_case('met1,0,0,met2,0,0,3.0e-04\n'), 1)


if __name__ == '__main__':
    unittest.main()
