"""P5 H2C Wishbone and idle-bridge UART regression (RTL SIM, xsim).
From repo root: ../venv/Scripts/python.exe -B v2/asic/h2c/tests/run_wb.py
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from run_images import CASES, IMG, HERE, V2, read_image
from run_echo import PROGRAM, frame
from run import receipt, sources
from suites import viv
from isa_diff import i_type, r_type, s_type, j_type

# Read the increment from WB-loaded DMEM so the result also checks the data boot path.
STREAM = [
    0x100002b7,                   # lui x5, 0x10000
    i_type(0, 5, 2, 4, 3),        # lw x4, 0(x5)
    0x200020b7,                   # lui x1, 0x20002
    i_type(0, 1, 2, 2, 3),        # lw x2, 0(x1)  (blocking)
    r_type(0, 4, 2, 0, 3),        # add x3, x2, x4
    s_type(8, 3, 1, 2),           # sw x3, 8(x1)
    j_type(-12, 0),
]


def main(gls=False):
    # gls: zero-delay gate level on the synthesized h2c_s3 netlist (same cases, UART at the synthesized 217
    # clocks per bit; the UART echo case is covered by run_echo_gls.py).
    top = HERE.parent / 'rtl/fault_v_h2c_top.sv'
    wb, echo = HERE / 'tb_h2c_wb.sv', HERE / 'tb_h2c_echo.sv'
    cases = [c for c in CASES if c[1] != 'echo.hex' and not c[4]]
    root = receipt('h2c_wb_gls' if gls else 'h2c_wb', stage='p5', extra=[
        top, wb, echo, Path(__file__), HERE / 'run_images.py', HERE / 'run_echo.py',
        V2 / 'bringup/host/fv_boot.py', V2 / 'verify/isa/isa_diff.py',
        *[IMG / c[1] for c in cases]])
    (root / 'verdict.txt').write_text('FAIL\n')
    if gls:
        import run_echo_gls as g
        hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (g.NET, g.LIB / 'sky130_fd_sc_hd.v')}
        (root / 'gls_inputs.json').write_text(json.dumps(hashes, indent=1) + '\n')
        for m in ('primitives.v', 'sky130_fd_sc_hd.v'):
            (root / m).write_text((g.LIB / m).read_text().replace('`default_nettype none', '`default_nettype wire'))
        bench = wb.read_text().replace('localparam int BIT = 16;', 'localparam int BIT = 217;')
        bench = bench.replace('fault_v_h2c_top #(.UART_CLKS_PER_BIT(BIT)) dut(', 'fault_v_h2c_top dut(')
        # mode 1 waits a fixed 1000 cycles for K's 'K' byte; at 217 clocks per bit one byte needs 2170
        bench = bench.replace('repeat (1000) @(negedge clk);', 'repeat (12*BIT) @(negedge clk);')
        wb = root / wb.name
        wb.write_text(bench)
        viv(root, 'xvlog', '-d', 'FUNCTIONAL', '-d', 'UNIT_DELAY', root / 'primitives.v', root / 'sky130_fd_sc_hd.v',
            g.LIB / 'sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v', g.NET)
        viv(root, 'xvlog', '--sv', wb)
    else:
        viv(root, 'xvlog', '--sv', *sources('h2t')[:-1], top, wb, echo)
    rows = []

    def simulate(tb, name):
        log = f'xsim_{name}.log'
        viv(root, 'xsim', tb.stem, '-runall', '-log', log)
        text = (root / log).read_text()
        ok = ('BOOTED' in text and '\nPASS' in text and not re.search(r'^(Fatal|ERROR)', text, re.M))
        return text, ok

    viv(root, 'xelab', wb.stem, '-s', wb.stem, '--debug', 'off')
    for name, img, gpio, _, _, want_tx, want_end in cases + [('stream', None, 0, '', False, [], {})]:
        if img:
            payload = read_image(IMG / img)
            words = struct.unpack(f'<{len(payload)//4}I', payload)
        else:
            words = STREAM
        mode = 2 if not img else int(name == 'k')
        (root / 'params.txt').write_text(f'{gpio} {len(words)} {mode}\n')
        (root / 'image.hex').write_text(''.join(f'{w:08x}\n' for w in words))
        text, ok = simulate(wb, name)
        tx = re.findall(r'^TX (\w\w)', text, re.M)
        end = (re.findall(r'^END .*', text, re.M) or [''])[-1]
        fields = dict(re.findall(r'(\w+)=(\w+)', end))
        ok = ok and bool(end) and tx == want_tx and all(fields.get(k) == v for k, v in want_end.items())
        if mode == 2:
            ok = ok and 'STREAM 64 ordered' in text
        rows.append(f'{"PASS" if ok else "FAIL"} {name} tx={tx} {end}')

    if gls:
        return finish(root, rows)
    (root / 'frame.hex').write_text(''.join(f'{b:02x}\n' for b in frame(PROGRAM)))
    viv(root, 'xelab', echo.stem, '-s', echo.stem, '--debug', 'off')
    text, ok = simulate(echo, 'uart_echo')
    rows.append(f'{"PASS" if ok else "FAIL"} uart_echo')
    return finish(root, rows)


def finish(root, rows):
    passed = sum(row.startswith('PASS') for row in rows)
    report = '\n'.join(rows) + f'\n{passed}/{len(rows)} PASS\n'
    print(report, end='')
    (root / 'results.txt').write_text(report)
    (root / 'verdict.txt').write_text('PASS\n' if passed == len(rows) else 'FAIL\n')
    return int(passed != len(rows))


if __name__ == '__main__':
    sys.exit(main('--gls' in sys.argv))
