"""H2C gate-level UART boot + RX echo (xsim, zero delay) on the synthesized core netlist (H2C_SYNTH_TAG, default h2c_s4). From repo root:
../venv/Scripts/python.exe -B v2/asic/h2c/tests/run_echo_gls.py
Same program and checks as run_echo.py; netlist read from WSL through \\\\wsl.localhost.
Receipt v2/evidence/runs/p5_h2c_echo_gls_<utc>_<id>/ (evidence class SIM, gate level, no timing)."""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V2 / 'verify/h2t'))
from run_echo import PROGRAM, frame                    # noqa: E402
from run import receipt                                # noqa: E402
from suites import viv                                 # noqa: E402

import os
TAG = os.environ.get("H2C_SYNTH_TAG", "h2c_s4")   # h2c_s3 predates H2T-4/H2T-5
NET = Path(r"\\wsl.localhost\Ubuntu-D\home\anton\fv2_asic\design_h2c\runs") / TAG / "06-yosys-synthesis/fault_v_h2c_top.nl.v"
LIB = V2.parents[1] / "gls_inputs_so2"

if __name__ == '__main__':
    tb = HERE / 'tb_h2c_echo_gls.sv'
    root = receipt('h2c_echo_gls', extra=[tb, Path(__file__)], stage='p5')
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (NET, LIB / 'primitives.v', LIB / 'sky130_fd_sc_hd.v', LIB / 'sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v')}
    (root / 'gls_inputs.json').write_text(json.dumps(hashes, indent=1) + '\n')
    for m in ('primitives.v', 'sky130_fd_sc_hd.v'):
        (root / m).write_text((LIB / m).read_text().replace('`default_nettype none', '`default_nettype wire'))
    (root / 'frame.hex').write_text(''.join(f'{b:02x}\n' for b in frame(PROGRAM)))
    viv(root, 'xvlog', '-d', 'FUNCTIONAL', '-d', 'UNIT_DELAY', root / 'primitives.v', root / 'sky130_fd_sc_hd.v',
        LIB / 'sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v', NET)
    viv(root, 'xvlog', '--sv', tb)
    viv(root, 'xelab', 'tb_h2c_echo_gls', '-s', 'tb_h2c_echo_gls', '--debug', 'off', '--timescale', '1ns/1ps')
    viv(root, 'xsim', 'tb_h2c_echo_gls', '-runall')
    for m in ('primitives.v', 'sky130_fd_sc_hd.v'):
        (root / m).unlink()
    text = (root / 'xsim.txt').read_text()
    print('\n'.join(l for l in text.splitlines() if re.match(r'(BOOTED|ECHO|PASS|Fatal|ERROR)', l)))
    ok = '\nPASS' in text and not re.search(r'^(Fatal|ERROR)', text, re.M)
    (root / 'verdict.txt').write_text('PASS\n' if ok else 'FAIL\n')
    sys.exit(not ok)
