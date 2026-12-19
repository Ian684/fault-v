"""Offline path tests. Never import the EDA tools or execute a shell script."""
import ast
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SO = HERE.parents[1] / 'h2/signoff'
H2C = {'FV2_PPA': 'h2c', 'FV2_TOP': 'fault_v_h2c_top'}
H2 = ('h2', 'fault_v_asic_top')
CASES = [({}, *H2), (H2C, 'h2c', 'fault_v_h2c_top')]
GDS = {
    'build_core_lvs_view.py': 3, 'verify_core_lvs_view.py': 1,
    'check_sliding_density_h2.py': 1, 'fill/check_full_fom_h2.py': 1,
    'fill/compose_fill.py': 1, 'fill/repair_fom_fill.py': 1, 'fill/repair_li_fill.py': 1,
}
GLS = {'power/gls/run_gls.py', 'power/peak/peak_gls.py', 'sdf/run_sdf_gls.py'}
SCRIPTS = set(GDS) | GLS | {
    'prepare_post.py', 'prepare_lvs_sta.py', 'signoff_verdict.py', 'identity_manifest.py',
    'fill/run_native_fill.py', 'gen_signoff_sdc.py',
}


class Parameters(unittest.TestCase):
    def test_paths(self):
        # Inspect actual expressions, including inside functions and scripts whose
        # module body would otherwise run KLayout, Magic or a simulator.
        self.assertEqual(SCRIPTS, {p.relative_to(SO).as_posix() for p in SO.rglob('*.py')
                                   if 'FV2_TOP' in p.read_text(encoding='utf8')})
        for env, ppa, top in CASES:
            with patch.dict(os.environ, env, clear=True):
                for script in sorted(SCRIPTS):
                    with self.subTest(script=script, ppa=ppa):
                        self.check_script(script, ppa, top)

    def check_script(self, script, ppa, top):
        path = SO / script
        tree = ast.parse(path.read_text(encoding='utf8'))
        compile(tree, str(path), 'exec')
        root = Path('workspace')
        scope = dict(os=os, R=root, impl='sample', tag='so1', CORNER='tt_nom', Path=Path,
                     args=SimpleNamespace(root=root, impl='sample', tag='so1'),
                     one=lambda _: Path('stream'), fill=Path('fill'))

        def value(node):
            return eval(compile(ast.Expression(node), str(path), 'eval'), scope)

        def read(name):
            node = next(n for n in ast.walk(tree) if isinstance(n, ast.Assign)
                        and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name)
            scope[name] = value(node.value)
            return scope[name]

        self.assertEqual((read('PPA'), read('TOP')), (ppa, top))
        local = root / 'ppa' / ppa / 'sample'
        wd = f'/work/ppa/{ppa}/sample'
        if script in ('prepare_post.py', 'prepare_lvs_sta.py', 'identity_manifest.py'):
            self.assertEqual(read('I'), local)
        if script.startswith('prepare_'):
            self.assertEqual(read('WD'), wd)
        if script == 'prepare_lvs_sta.py':
            self.assertEqual(read('nl'), f'{wd}/signoff/so1/runs/so1/fill/{top}.nl.v')
            self.assertEqual(read('gds'), Path('stream') / f'{top}.gds')
        if script == 'signoff_verdict.py':
            self.assertEqual(read('directory'), local / 'signoff/so1')
        if script in GDS:
            cells = [value(n.args[0]) for n in ast.walk(tree) if isinstance(n, ast.Call)
                     and isinstance(n.func, ast.Attribute) and n.func.attr in ('cell', 'create_cell')
                     and isinstance(n.args[0], ast.Name) and n.args[0].id == 'TOP']
            self.assertEqual(cells, [top] * GDS[script])
        if script in GLS:
            self.assertEqual(read('NET'), top + '.nl.v')
        if script == 'sdf/run_sdf_gls.py':
            self.assertTrue(read('SDF').as_posix().endswith(
                f'/ppa/{ppa}/p860x590k5r/signoff/so2/sdf/so2_tt_nom.sdf'))
        if script == 'fill/run_native_fill.py':
            names = [value(n) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr)]
            self.assertCountEqual(names, [top + '.gds'] * 3 + [top + '_fill_pattern_*_*.mag',
                                                              top + '_fill_pattern.gds.gz'])
        print(script, 'ppa/' + ppa, top)

    def test_sdc(self):
        fixture = runpy.run_path(str(SO / 'test_gen_signoff_sdc.py'))['NETLIST']
        for env, ppa, top in CASES:
            with patch.dict(os.environ, env, clear=True), tempfile.TemporaryDirectory(dir=HERE) as tmp:
                net = Path(tmp) / (top + '.nl.v')
                out = Path(tmp) / 'sdc'
                net.write_text(fixture)
                script = str(SO / 'gen_signoff_sdc.py')
                with patch.object(sys, 'argv', [script, str(net), str(out)]), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    if ppa == 'h2c':
                        with self.assertRaises(AssertionError):
                            runpy.run_path(script)
                        net.write_text(fixture.replace('endmodule', """
  sky130_fd_sc_hd__dfrtp_1 s0 (.D(uart_d), .Q(sq));
  sky130_fd_sc_hd__dfrtp_1 s1 (.D(sq), .Q(sout));
endmodule"""))
                    runpy.run_path(script)
                sdc = (out / 'constraints_reviewed.sdc').read_text()
                self.assertIn('uart_rx u0/D', sdc)
                self.assertEqual('uart_rx s0/D' in sdc, ppa == 'h2c')
                self.assertNotIn('uart_rx_0', sdc)
                self.assertEqual(len(json.loads((out / 'endpoints.json').read_text())['inputs']),
                                 4 if ppa == 'h2c' else 3)

    def test_driver_matches_readme(self):
        self.assertIn((HERE / 'h2c_so1.sh').read_text(), (HERE / 'README.md').read_text())


if __name__ == '__main__':
    unittest.main()
