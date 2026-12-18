"""Sweep requested WB Hz and core mV. Live adapters must be supplied by the owner."""
import argparse
import csv
import io
from pathlib import Path


def set_voltage(mv):
    raise NotImplementedError("PSU adapter required")


def set_frequency(hz):
    raise NotImplementedError("clock adapter required")


def sweep(frequencies, voltages, output, *, check, hold_reset, shutdown,
          voltage=set_voltage, clock=set_frequency):
    """check releases reset, boots and returns bool. Exceptions abort the run."""
    frequencies, voltages = list(frequencies), list(voltages)
    for axis in (frequencies, voltages):
        if not axis or any(type(n) is not int or n <= 0 for n in axis) or len(set(axis)) != len(axis):
            raise ValueError("axes require distinct positive integers")
    writer = csv.writer(output)
    writer.writerow(["frequency_hz", "core_mv", "result", "error_type"])
    results = {}
    try:
        for mv in voltages:
            for hz in frequencies:
                try:
                    hold_reset()
                    voltage(mv)
                    clock(hz)
                    passed = check(hz, mv)
                    if type(passed) is not bool:
                        raise TypeError("check must return bool")
                except Exception as exc:
                    writer.writerow([hz, mv, "ERROR", type(exc).__name__])
                    output.flush()
                    raise
                verdict = "PASS" if passed else "FAIL"
                results[hz, mv] = verdict
                writer.writerow([hz, mv, verdict, ""])
                output.flush()
    finally:
        shutdown()
    return results


def render(results):
    frequencies = list(dict.fromkeys(h for h, _ in results))
    voltages = list(dict.fromkeys(v for _, v in results))
    width = max(6, *(len(str(h)) for h in frequencies))
    lines = ["mV / Hz " + " ".join(str(h).rjust(width) for h in frequencies)]
    for mv in voltages:
        cells = (results.get((hz, mv), "-").rjust(width) for hz in frequencies)
        lines.append(f"{mv:7} " + " ".join(cells))
    return "\n".join(lines)


class Fake:
    """Synthetic diagonal for exercising the host, with arbitrary test units."""
    def __init__(self):
        self.state = "off"

    def hold_reset(self):
        self.state = "reset"

    def voltage(self, mv):
        if self.state != "reset":
            raise AssertionError("voltage outside reset")
        self.mv = mv
        self.state = "powered"

    def clock(self, hz):
        if self.state != "powered":
            raise AssertionError("clock before supply")
        self.hz = hz
        self.state = "ready"

    def check(self, hz, mv):
        if self.state != "ready" or (hz, mv) != (self.hz, self.mv):
            raise AssertionError("wrong point")
        self.state = "running"
        return hz <= mv * 10000

    def shutdown(self):
        self.state = "off"


def demo(output):
    dut = Fake()
    results = sweep([10000, 20000], [1, 2], output, check=dut.check,
                    hold_reset=dut.hold_reset, shutdown=dut.shutdown,
                    voltage=dut.voltage, clock=dut.clock)
    if dut.state != "off":
        raise AssertionError("missing shutdown")
    return results


def self_test():
    out = io.StringIO()
    table = render(demo(out))
    rows = list(csv.DictReader(io.StringIO(out.getvalue())))
    if [r["result"] for r in rows] != ["PASS", "FAIL", "PASS", "PASS"]:
        raise AssertionError(rows)
    if table.split() != "mV / Hz 10000 20000 1 PASS FAIL 2 PASS PASS".split():
        raise AssertionError(table)
    dut = Fake()
    try:
        sweep([1], [1], out, check=dut.check, hold_reset=dut.hold_reset, shutdown=dut.shutdown)
    except NotImplementedError:
        if dut.state != "off" or "ERROR,NotImplementedError" not in out.getvalue():
            raise AssertionError("error handling")
    else:
        raise AssertionError("missing adapter should abort")
    print("PASS shmoo")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--demo", type=Path, metavar="NEW_CSV", help="synthetic DUT only")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        with args.demo.open("x", newline="", encoding="utf-8") as output:
            print("SYNTHETIC DATA")
            print(render(demo(output)))
