"""H2T-2 divider unit test (tb_div.sv). From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/div.py [N]"""
import json
import re
import sys

from run import HERE, V2, receipt
from suites import viv

n = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
root = receipt('div', extra=[HERE / 'tb_div.sv'], stage='h2t2')
viv(root, 'xvlog', '--sv', V2 / 'rtl/h2t/h2t_div.sv', HERE / 'tb_div.sv')
viv(root, 'xelab', 'tb_div', '-s', 'tb_div', '--debug', 'off')
(root / 'div_n.txt').write_text(f'{n}\n')
viv(root, 'xsim', 'tb_div', '-runall')
text = (root / 'xsim.txt').read_text()
m = re.search(r'DIVTEST count=(\d+) errors=(\d+) max_latency=(\d+)', text)
result = {'count': int(m[1]), 'errors': int(m[2]), 'max_latency_cycles': int(m[3]), 'random': n,
          'verdict': 'PASS' if m and m[2] == '0' and int(m[3]) <= 34 else 'FAIL'}
(root / 'result.json').write_text(json.dumps(result, indent=2))
print(result)
sys.exit(result['verdict'] != 'PASS')
