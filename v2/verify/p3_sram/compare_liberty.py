"""Compare the P3 SRAM ngspice measurements with its TT Liberty tables."""

import argparse
from bisect import bisect_right
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import sys


MACRO = "sky130_sram_2kbyte_1rw1r_32x512_8"
READ_PATTERNS = {3: 0xA5A5A5A5, 4: 0x5A5A5A5A}
BITS = range(4)
SLEW_NS = 0.05
LOAD_FF = 5.0


def read_measurements(path):
    measurements = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"\s*([dv]_r\d+_b\d+)\b\s*(?:=\s*)?(\S*)", line, re.I)
            if not match:
                continue
            name, token = match.groups()
            try:
                value = float(token)
            except ValueError:
                value = math.nan
            measurements[name.lower()] = value if math.isfinite(value) else None
    return measurements


def read_period_ns(path):
    bench = path.read_text(encoding="utf-8")
    match = re.search(r"^\s*\S+\s+clk0\s+0\s+PULSE\s*\(([^)]*)\)", bench, re.I | re.M)
    if not match:
        raise ValueError("tb.cir has no clk0 PULSE source")
    fields = re.split(r"[\s,]+", match[1].strip())
    if len(fields) != 7 or not fields[6].lower().endswith("n"):
        raise ValueError("expected mk_tb.py's seven clk0 PULSE fields with period in ns")
    period_ns = float(fields[6][:-1])
    if not math.isfinite(period_ns) or period_ns <= 0:
        raise ValueError("the clk0 period must be finite and positive")
    return period_ns


@dataclass
class LibertyGroup:
    kind: str
    name: str
    attrs: dict = field(default_factory=dict)
    groups: list = field(default_factory=list)

    def children(self, kind):
        return [group for group in self.groups if group.kind == kind]


# The macro uses simple attributes, parenthesized attributes and nested groups.
QUOTED = r'"(?:\\.|[^"\\])*"'
STATEMENT = re.compile(
    r"\s*(?:/\*.*?\*/|//[^\n]*|\\\r?\n|(?P<close>\})|"
    rf"(?P<key>\w+)\s*(?:\((?P<args>(?:{QUOTED}|[^\")])*)\)\s*(?P<end>[;{{])|"
    rf":\s*(?P<value>(?:{QUOTED}|[^\";])*)\s*;))",
    re.S,
)


def parse_liberty(source):
    root = LibertyGroup("", "")
    stack = [root]
    offset = 0
    source = source.rstrip()
    while offset < len(source):
        statement = STATEMENT.match(source, offset)
        if not statement:
            raise ValueError(f"unexpected Liberty syntax near {source[offset:offset + 60]!r}")
        offset = statement.end()
        if statement["close"]:
            if len(stack) == 1:
                raise ValueError("unmatched closing brace in Liberty file")
            stack.pop()
        elif statement["key"]:
            key = statement["key"]
            if statement["value"] is not None:
                stack[-1].attrs[key] = [statement["value"].strip().strip('"')]
                continue
            args = [
                quoted or bare
                for quoted, bare in re.findall(rf'({QUOTED})|([^,\s\\]+)', statement["args"])
            ]
            args = [arg.strip('"') for arg in args]
            if statement["end"] == "{":
                group = LibertyGroup(key, " ".join(args))
                stack[-1].groups.append(group)
                stack.append(group)
            else:
                stack[-1].attrs[key] = args
    if len(stack) != 1:
        raise ValueError("unclosed Liberty group")
    library, = root.children("library")
    return library


def unit_scale(unit, scales):
    match = re.fullmatch(r"\s*([\d.eE+-]+)\s*([a-zA-Z]+)\s*", unit)
    if not match or match[2].lower() not in scales:
        raise ValueError(f"unsupported Liberty unit {unit!r}")
    scale = float(match[1]) * scales[match[2].lower()]
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError(f"invalid Liberty unit {unit!r}")
    return scale


def numbers(parts):
    return [float(value) for part in parts for value in part.replace(",", " ").split()]


def bracket(axis, point):
    if not axis or any(not math.isfinite(value) for value in axis) or any(
        left >= right for left, right in zip(axis, axis[1:])
    ):
        raise ValueError("Liberty table indices must be finite and strictly increasing")
    outside = not axis[0] <= point <= axis[-1]
    if len(axis) == 1:
        return 0, 0, 0.0, outside
    # Keep the nearest segment when extrapolating beyond the grid.
    lo = max(0, min(bisect_right(axis, point) - 1, len(axis) - 2))
    hi = lo + 1
    return lo, hi, (point - axis[lo]) / (axis[hi] - axis[lo]), outside


def table_delay(table, template, points):
    attrs = {**template.attrs, **table.attrs}
    axes = [numbers(attrs[f"index_{i}"]) for i in (1, 2)]
    variables = [attrs[f"variable_{i}"][0] for i in (1, 2)]
    if set(variables) != set(points):
        raise ValueError(f"unexpected Liberty delay table variables {variables}")
    rows = [numbers([row]) for row in table.attrs["values"]]
    if len(rows) != len(axes[0]) or any(len(row) != len(axes[1]) for row in rows):
        raise ValueError("Liberty delay table dimensions do not match its indices")
    i, j, x, outside_1 = bracket(axes[0], points[variables[0]])
    k, l, y, outside_2 = bracket(axes[1], points[variables[1]])
    lower = rows[i][k] + y * (rows[i][l] - rows[i][k])
    upper = rows[j][k] + y * (rows[j][l] - rows[j][k])
    return lower + x * (upper - lower), outside_1 or outside_2


def covers_bit(pin, bit):
    match = re.fullmatch(r"dout0\[(\d+)(?::(\d+))?\]", pin.name)
    if not match:
        return False
    first, last = int(match[1]), int(match[2] or match[1])
    return min(first, last) <= bit <= max(first, last)


def liberty_delays(path):
    library = parse_liberty(path.read_text(encoding="utf-8"))
    time_ns = unit_scale(
        library.attrs["time_unit"][0], {"s": 1e9, "ms": 1e6, "us": 1e3, "ns": 1, "ps": 1e-3, "fs": 1e-6}
    )
    cap_ff = unit_scale(
        "".join(library.attrs["capacitive_load_unit"]), {"f": 1e15, "nf": 1e6, "pf": 1e3, "ff": 1, "af": 1e-3}
    )
    points = {
        "input_net_transition": SLEW_NS / time_ns,
        "total_output_net_capacitance": LOAD_FF / cap_ff,
    }
    templates = {group.name: group for group in library.children("lu_table_template")}
    cell, = [group for group in library.children("cell") if group.name == MACRO]
    pins = cell.children("pin")
    bus_arcs = []
    for bus in cell.children("bus"):
        if bus.name == "dout0":
            pins.extend(bus.children("pin"))
            bus_arcs.extend(bus.children("timing"))

    delays = {}
    for bit in BITS:
        arcs = [arc for pin in pins if covers_bit(pin, bit) for arc in pin.children("timing")]
        arcs = [
            arc for arc in arcs + bus_arcs
            if arc.attrs.get("related_pin") == ["clk0"]
            and arc.children("cell_rise") and arc.children("cell_fall")
        ]
        rising = [arc for arc in arcs if arc.attrs.get("timing_type") == ["rising_edge"]]
        chosen = rising or arcs
        if len(chosen) != 1:
            raise ValueError(f"expected one clk0 delay arc for dout0[{bit}], found {len(chosen)}")
        arc = chosen[0]
        timing_type = arc.attrs.get("timing_type", ["unspecified"])[0]
        for level, name in ((1, "cell_rise"), (0, "cell_fall")):
            table, = arc.children(name)
            delay, extrapolated = table_delay(table, templates[table.name], points)
            delay_ns = delay * time_ns
            if not math.isfinite(delay_ns):
                raise ValueError(f"non-finite Liberty {name} for dout0[{bit}]")
            delays[bit, level] = delay_ns, extrapolated, timing_type
    return delays


def compare(run_dir, liberty_file):
    period_ns = read_period_ns(run_dir / "tb.cir")
    measurements = read_measurements(run_dir / "meas.txt")
    delays = liberty_delays(liberty_file)
    rows = []
    unavailable = {}
    for cycle, word in READ_PATTERNS.items():
        cycle_index = cycle - 1
        edge_ns = (cycle_index + 0.5) * period_ns
        for bit in BITS:
            crossing_name, voltage_name = f"d_r{cycle}_b{bit}", f"v_r{cycle}_b{bit}"
            crossing = measurements.get(crossing_name)
            voltage = measurements.get(voltage_name)
            for name in (crossing_name, voltage_name):
                if measurements.get(name) is None:
                    unavailable[name] = "failed or invalid" if name in measurements else "missing"
            expected = (word >> bit) & 1
            value_pass = None
            if voltage is not None:
                value_pass = voltage > 1.62 if expected else voltage < 0.18
            measured_ns = crossing * 1e9 - edge_ns if crossing is not None else None
            liberty_ns, extrapolated, timing_type = delays[bit, expected]
            rows.append({
                "cycle": cycle,
                "bit": bit,
                "expected_bit": expected,
                "voltage_v": voltage,
                "read_value_pass": value_pass,
                "clk0_rise_ns": edge_ns,
                "measured_delay_ns": measured_ns,
                "liberty_delay_ns": liberty_ns,
                "ratio": measured_ns / liberty_ns if measured_ns is not None and liberty_ns else None,
                "liberty_table": "cell_rise" if expected else "cell_fall",
                "liberty_timing_type": timing_type,
                "liberty_extrapolated": extrapolated,
            })
    overall = {
        "read_values_passed": sum(row["read_value_pass"] is True for row in rows),
        "read_values_failed": sum(row["read_value_pass"] is False for row in rows),
        "read_values_unavailable": sum(row["read_value_pass"] is None for row in rows),
        "unavailable_measurements": unavailable,
        "clock_edge_mismatch": any(row["liberty_timing_type"] == "falling_edge" for row in rows),
    }
    return {
        "period_ns": period_ns,
        "input_slew_ns": SLEW_NS,
        "output_load_ff": LOAD_FF,
        "reads": rows,
        "overall": overall,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("liberty_file", type=Path)
    parser.add_argument("out_json", type=Path)
    args = parser.parse_args(argv)
    try:
        report = compare(args.run_dir, args.liberty_file)
        payload = json.dumps(report, indent=2, allow_nan=False)
        args.out_json.write_text(payload + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError) as exc:
        print(f"compare_liberty: {exc}", file=sys.stderr)
        return 2

    print(payload)
    overall = report["overall"]
    if overall["clock_edge_mismatch"]:
        print("SPICE delays use the clk0 rising edge. Liberty uses the falling edge.", file=sys.stderr)
    print(
        f"Overall read values: {overall['read_values_passed']} passed, "
        f"{overall['read_values_failed']} failed, {overall['read_values_unavailable']} unavailable. "
        f"Missing or failed measurements: {len(overall['unavailable_measurements'])}.",
        file=sys.stderr,
    )
    return int(bool(overall["unavailable_measurements"] or overall["read_values_failed"]))


if __name__ == "__main__":
    sys.exit(main())
