"""H2C core-top UART boot + RX echo test (xsim). From repo root:
../venv/Scripts/python.exe -B v2/asic/h2c/tests/run_echo.py
Receipt v2/evidence/runs/p5_h2c_echo_<utc>_<id>/ (evidence class SIM, RTL level)."""
import re
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[2]
sys.path.insert(0, str(V2 / 'verify/h2t'))
sys.path.insert(0, str(V2 / 'verify/isa'))
from run import receipt, sources                       # noqa: E402
from suites import viv                                 # noqa: E402
from isa_diff import i_type, s_type, b_type, j_type    # noqa: E402

# Echo loop in halt mode (reset default): wait for UART RX valid, read, pop, transmit byte + 1, repeat.
PROGRAM = [0x200000b7,                     # lui  x1, 0x20000
           i_type(0x104, 1, 2, 2, 3),      # lw   x2, 0x104(x1)   UART status
           i_type(4, 2, 7, 2, 0x13),       # andi x2, x2, 4       RX valid
           b_type(-8, 0, 2, 0),            # beq  x2, x0, -8
           i_type(0x108, 1, 2, 3, 3),      # lw   x3, 0x108(x1)   RX data (no side effect)
           s_type(0x108, 0, 1, 2),         # sw   x0, 0x108(x1)   pop
           i_type(1, 3, 0, 3, 0x13),       # addi x3, x3, 1
           i_type(0xff, 3, 7, 3, 0x13),    # andi x3, x3, 0xff
           s_type(0x100, 3, 1, 2),         # sw   x3, 0x100(x1)   TX
           j_type(-32, 0)]                 # jal  x0, -32


def frame(words):
    image = struct.pack(f'<{len(words)}I', *words)
    return b'FV\x01\x00' + struct.pack('<H', len(words)) + image + struct.pack('<I', zlib.crc32(image))


if __name__ == '__main__':
    tb, top = HERE / 'tb_h2c_echo.sv', HERE.parent / 'rtl/fault_v_h2c_top.sv'
    root = receipt('h2c_echo', extra=[tb, top, Path(__file__)], stage='p5')
    (root / 'frame.hex').write_text(''.join(f'{b:02x}\n' for b in frame(PROGRAM)))
    viv(root, 'xvlog', '--sv', *sources('h2t')[:-1], top, tb)
    viv(root, 'xelab', 'tb_h2c_echo', '-s', 'tb_h2c_echo', '--debug', 'off')
    viv(root, 'xsim', 'tb_h2c_echo', '-runall')
    text = (root / 'xsim.txt').read_text()
    print('\n'.join(l for l in text.splitlines() if re.match(r'(BOOTED|ECHO|PASS|Fatal|ERROR)', l)))
    ok = '\nPASS' in text and not re.search(r'^(Fatal|ERROR)', text, re.M)
    (root / 'verdict.txt').write_text('PASS\n' if ok else 'FAIL\n')
    sys.exit(not ok)
