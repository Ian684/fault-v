"""Run the P8 bring-up images (v2/bringup/images) on the H2C core top in RTL simulation (xsim) and check each against
the expectations in v2/bringup/BRINGUP_PLAN.md. From repo root:
../venv/Scripts/python.exe -B v2/asic/h2c/tests/run_images.py
Receipt v2/evidence/runs/p5_h2c_images_<utc>_<id>/ (evidence class SIM, RTL level)."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[2]
sys.path.insert(0, str(V2 / 'verify/h2t'))
sys.path.insert(0, str(V2 / 'bringup/host'))
from run import receipt, sources        # noqa: E402
from suites import viv                  # noqa: E402
from fv_boot import build_frame, corrupt_crc, read_image   # noqa: E402

IMG = V2 / 'bringup/images'
EBREAK = dict(halted='1', cause='9', fault_addr='00000000')
# name, image, gpio_in, echo bytes, bad CRC, expected TX bytes, expected END fields (BRINGUP_PLAN steps 5-8)
CASES = [
    ('k', 'k.hex', 0, '', False, ['4b'], {}),
    ('k_badcrc', 'k.hex', 0, '', True, None, {}),
    ('echo', 'echo.hex', 0, '5ac3', False, ['5b', 'c4'], {}),
    *[(f'gpio{g}', 'gpio.hex', g, '', False, [], dict(EBREAK, gpio='05af'[g], fault_pc='00000014')) for g in range(4)],
    ('div', 'div.hex', 0, '', False, [], dict(EBREAK, gpio='4', fault_pc='00000014')),
    ('dot4', 'dot4.hex', 0, '', False, [], dict(EBREAK, gpio='4', fault_pc='00000010')),
    ('epoch', 'epoch.hex', 0, '', False, ['01'], dict(EBREAK, gpio='1', fault_pc='00000024')),
]

if __name__ == '__main__':
    tb, top = HERE / 'tb_h2c_image.sv', HERE.parent / 'rtl/fault_v_h2c_top.sv'
    root = receipt('h2c_images', extra=[tb, top, Path(__file__), V2 / 'bringup/host/fv_boot.py',
                                        *sorted(IMG.glob('*.hex'))], stage='p5')
    viv(root, 'xvlog', '--sv', *sources('h2t')[:-1], top, tb)
    viv(root, 'xelab', 'tb_h2c_image', '-s', 'tb_h2c_image', '--debug', 'off')
    rows, fails = [], 0
    for name, img, gpio, echo, bad, tx_want, end_want in CASES:
        frame = build_frame(read_image(IMG / img))
        if bad:
            frame = corrupt_crc(frame)
        (root / 'frame.hex').write_text(''.join(f'{b:02x}\n' for b in frame))
        (root / 'params.txt').write_text(f"{gpio} {1000 if bad else 300000} {echo or '-'}\n")
        viv(root, 'xsim', 'tb_h2c_image', '-runall', '-log', f'xsim_{name}.log')
        text = (root / f'xsim_{name}.log').read_text()
        tx = re.findall(r'^TX (\w\w)', text, re.M)
        end = dict(re.findall(r'(\w+)=(\w+)', (re.findall(r'^END .*', text, re.M) or [''])[-1]))
        if bad:
            ok = 'NOBOOT boot_error=1' in text and not tx
        else:
            ok = 'BOOTED' in text and tx == tx_want and all(end.get(k) == v for k, v in end_want.items()) \
                and 'BADSTOP' not in text
        fails += not ok
        rows.append(f"{'PASS' if ok else 'FAIL'} {name:9s} tx={' '.join(tx) or '-'} "
                    + ' '.join(f'{k}={end.get(k)}' for k in ('halted', 'cause', 'gpio', 'fault_pc', 'fault_addr',
                                                            'trap_cause')))
    report = '\n'.join(rows) + f'\n{len(CASES) - fails}/{len(CASES)} PASS\n'
    print(report, end='')
    (root / 'results.txt').write_text(report)
    (root / 'verdict.txt').write_text('PASS\n' if not fails else 'FAIL\n')
    sys.exit(bool(fails))
