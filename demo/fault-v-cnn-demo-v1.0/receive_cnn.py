"""PYNQ receiver, v1.0 RX-overrun mitigation; compatible with Python 3.6.
No retry, no golden injection, and no relaxation of board acceptance.
"""
import gc
import hashlib
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def receive_priority():
    """Temporarily request low RT round-robin priority for the polling window.

    Root on PYNQ normally has permission. If unavailable, keep the original
    scheduler and record why. Never leave the process at RT priority while
    performing SSH output, disk operations, or the next reset delay.
    """
    info = {'scheduler': 'unchanged', 'rt_priority': None}
    old = None
    changed = False
    gc_was_enabled = gc.isenabled()
    try:
        try:
            old = (os.sched_getscheduler(0), os.sched_getparam(0))
            os.sched_setscheduler(0, os.SCHED_RR, os.sched_param(10))
            changed = True
            info.update(scheduler='SCHED_RR', rt_priority=10)
        except (AttributeError, OSError) as exc:
            info['scheduler_warning'] = str(exc)
        if gc_was_enabled:
            gc.disable()
        yield info
    finally:
        try:
            if changed:
                os.sched_setscheduler(0, old[0], old[1])
        finally:
            if gc_was_enabled:
                gc.enable()


def capture(uart, control, expected=153):
    """Drain FIFO immediately, then require 10 ms quiet after CPU halt.

    Capture fails on any short/long packet or latched UART error. Time gaps
    are observational diagnostics, not a substitute for the UART flags.
    """
    data = bytearray(expected)
    count = errors = debug = 0
    max_gap = 0.0
    now = time.monotonic
    read_uart = uart.read
    read_control = control.read
    last = now()
    deadline = last + 8.0
    quiet_since = None

    def diagnostics():
        return 'bytes={} expected={} errors={} debug={:#x} max_poll_gap_us={:.1f}'.format(
            count, expected, errors, debug, max_gap * 1e6)

    while True:
        t = now()
        max_gap = max(max_gap, t - last)
        last = t
        if t >= deadline:
            raise RuntimeError('UART timeout: ' + diagnostics())
        status = read_uart(8)
        errors |= status & 0xe0
        if status & 1:
            if count >= expected:
                raise RuntimeError('Excess UART bytes: ' + diagnostics())
            data[count] = read_uart(0) & 255
            count += 1
            quiet_since = None
            continue
        debug = read_control(8)
        if not debug & 4:
            quiet_since = None
            continue
        if quiet_since is None:
            quiet_since = t
        elif t - quiet_since >= 0.010:
            status = read_uart(8)
            errors |= status & 0xe0
            if status & 1:
                quiet_since = None
                continue
            if count != expected:
                raise RuntimeError('Short UART packet: ' + diagnostics())
            if errors:
                raise RuntimeError('UART error flags: ' + diagnostics())
            return data, errors, debug, round(max_gap * 1e6, 1)


def main():
    from pynq import Overlay, MMIO
    from pynq.ps import Clocks
    root = Path(__file__).resolve().parent
    request_id = sys.argv[2]
    if not re.fullmatch(r'[a-f0-9]{32}', request_id):
        raise ValueError('Invalid request ID')
    identity_bytes = (root / 'fpga_identity.json').read_bytes()
    if hashlib.sha256(identity_bytes).hexdigest() != sys.argv[3]:
        raise RuntimeError('Identity file mismatch')
    identity = json.loads(identity_bytes.decode('utf-8'))
    images = ['fault_v_extension_c.bit', 'fault_v_extension_c.hwh']
    for name in images:
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != identity[name]:
            raise RuntimeError('Image identity mismatch')
    case_id = int(sys.argv[1])
    if case_id not in range(4):
        raise ValueError('Invalid case')
    overlay = Overlay(str(root / images[0]))
    clock = float(Clocks.fclk0_mhz)
    if not 49.99 <= clock <= 50.01:
        raise RuntimeError('Unexpected clock')
    uart = MMIO(0x42C00000, 0x1000)
    control = MMIO(0x41200000, 0x1000)
    runs = []
    try:
        for n in range(1, 10):
            variant = (n - 1) % 3
            selector = case_id + 4 * variant
            control.write(0, selector * 2)
            time.sleep(.03)
            uart.write(12, 3)
            # Read clears latched UART error bits. CPU is still held in reset.
            before = uart.read(8)
            if before & 1:
                raise RuntimeError('RX FIFO nonempty immediately after reset')
            try:
                with receive_priority() as scheduler:
                    control.write(0, selector * 2 + 1)
                    data, errors, debug, gap = capture(uart, control)
            except Exception as exc:
                raise RuntimeError('run={} selector={} scheduler={} {}'.format(
                    n, selector, scheduler if 'scheduler' in locals() else 'unknown', exc))
            cycles = debug >> 13
            if errors or (debug & 0x1fff) != 0x1205 or not 0 < cycles < 0x7ffff or len(data) != 153:
                raise RuntimeError('UART/debug mismatch: bytes={} errors={} debug={:#x}'.format(len(data), errors, debug))
            rx = dict(scheduler, max_poll_gap_us=gap, pre_run_status=before)
            runs.append(dict(run=n, variant=variant, cycles=cycles,
                             uart_hex=data.hex(), uart_errors=errors, debug=debug,
                             status=debug & 3, halt_cause=(debug >> 9) & 15,
                             rx_diagnostics=rx))
            print('CAPTURED CNN run={} bytes={}'.format(n, len(data)), flush=True)
            print('RX_DIAGNOSTICS run={} {}'.format(n, json.dumps(rx, sort_keys=True)), flush=True)
        result = dict(request_id=request_id, clock_mhz=clock, runs=runs,
                      case_id=case_id, image_sha256={k: identity[k] for k in images},
                      physical_benchmark_run=True)
        target = root / ('board_result_' + request_id + '.json')
        tmp = target.with_suffix('.tmp')
        tmp.write_text(json.dumps(result, indent=2), encoding='utf-8')
        tmp.replace(target)
        print('CNN UART CAPTURE COMPLETE', flush=True)
    finally:
        control.write(0, 0)


if __name__ == '__main__':
    main()
