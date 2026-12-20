"""Render one routed signoff screen. Supply only routed outputs from the same run.

From the repo root, preview H2 with
  python v2/docs/datasheet/fill_impl.py v2/evidence/g9/so2/verdict.json \
    --metrics v2/evidence/g9/so2/metrics/so2.json \
    --metrics v2/evidence/g9/so2/metrics/so2_sta.json

Verdict checks take precedence. Extra files supply missing keys in command order.
Use --state for a LibreLane state with nested metrics. An explicit routed flop
count can be supplied as design__instance__count__flops. Sequential cells may
include latches. The caller is responsible for matching run and design identity.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

BEGIN = b"<!-- IMPL:BEGIN -->"
END = b"<!-- IMPL:END -->"
NA = "not available"


def read_source(path):
    data = path.read_bytes()
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return obj, (path.as_posix(), hashlib.sha256(data).hexdigest())


def escape(text):
    return text.replace("|", r"\|").replace("\n", " ").replace("\r", " ").replace("<", "&lt;")


def render(verdict, extras):
    doc, receipt = read_source(verdict)
    checks = doc.get("checks", {})
    if not isinstance(checks, dict):
        raise ValueError("expected a checks object")
    values = {}
    for name, check in checks.items():
        prefix, _, key = name.partition(":")
        if prefix.startswith("fill/reports/"):
            key = name
        elif prefix not in ("sta", "post", "ir", "lvs", "lvs_bad"):
            continue
        elif prefix == "lvs_bad":
            key = name
        if isinstance(check, dict):
            values[key] = (check.get("value"), receipt)

    for path in extras:
        data, source = read_source(path)
        metrics = data.get("metrics", data)
        if not isinstance(metrics, dict):
            raise ValueError(f"{path} must contain a metrics object")
        for key, value in metrics.items():
            if key not in values or values[key][0] is None:
                values[key] = (value, source)

    lines = ["| Implementation | Value | Evidence | Source file | SHA-256 |",
             "|---|---:|---|---|---|"]

    def row(label, key, fmt=",", scale=1):
        value, (path, digest) = values.get(key, (None, receipt))
        result = NA
        if fmt == "screen":
            if type(value) is bool:
                result = "PASS" if value else "FAIL"
        elif fmt == "verdict":
            if value in ("PASS", "FAIL"):
                result = value
        elif type(value) in (int, float) and math.isfinite(value):
            result = format(value * scale, fmt)
            # Do not round a small violation to zero.
            if value and float(result.replace(",", "")) == 0:
                result = f"{value * scale:.6g}"
        lines.append(f"| {escape(label)} | {result} | ROUTED | `{escape(path)}` | `{digest}` |")

    values["verdict"] = (doc.get("verdict"), receipt)
    row("Metric screen", "verdict", "verdict")
    for label, key in (("Die", "die__area"), ("Core", "core__area"),
                       ("Standard-cell", "instance__area__stdcell"),
                       ("Macro", "instance__area__macros")):
        row(f"{label} area (mm²)", "design__" + key, ".3f", 1e-6)
    row("Instance utilisation (fraction)", "design__instance__utilization", ".6g")
    for label, suffix in (("Instances", ""), ("Standard cells", "__stdcell"),
                          ("Macros", "__macros"), ("Fillers", "__class:fill_cell"),
                          ("Antenna diodes", "__class:antenna_cell"),
                          ("Sequential cells", "__class:sequential_cell"),
                          ("Flops", "__flops")):
        row(label, "design__instance__count" + suffix)

    corners = sorted({key.split("__corner:", 1)[1] for key in values
                      if "__corner:" in key and key.startswith(("timing__", "design__max_"))})
    for corner in ["", *corners]:
        suffix = "__corner:" + corner if corner else ""
        where = corner or "aggregate"
        for kind in ("setup", "hold"):
            row(f"{kind.title()} WS (ns) · {where}", f"timing__{kind}__ws{suffix}", "+.3f")
        for kind in ("slew", "cap", "fanout"):
            row(f"Max {kind} violations · {where}", f"design__max_{kind}_violation__count{suffix}")

    row("KLayout DRC errors", "klayout__drc_error__count")
    row("LVS errors", "design__lvs_error__count")
    row("LVS negative-control errors", "lvs_bad:design__lvs_error__count")
    row("Antenna violations", "route__antenna_violation__count")
    row("Antenna violating nets", "antenna__violating__nets")
    row("Worst static IR drop (mV)", "ir__drop__worst", ".3f", 1000)
    row("Total power estimate (mW)", "power__total", ".1f", 1000)
    row("Sliding density", "fill/reports/sliding_density.json:all_numeric_density_checks_pass", "screen")
    row("Dummy grid", "fill/reports/dummy_grid.json:screen_pass", "screen")
    row("FOM geometry", "fill/reports/fom_geometry.json:screen_pass", "screen")
    row("BEOL fill DRC items", "fill/reports/fill_beol.rdb:items")
    row("BEOL fill DRC categories", "fill/reports/fill_beol.rdb:categories")
    return "\n".join(lines)


def replace_block(path, table):
    original = path.read_bytes()
    if original.count(BEGIN) != 1 or original.count(END) != 1 or original.index(BEGIN) > original.index(END):
        raise ValueError("expected exactly one ordered pair of IMPL markers")
    before, _, rest = original.partition(BEGIN)
    body, _, after = rest.partition(END)
    newline = b"\r\n" if body.startswith(b"\r\n") else b"\n"
    block = table.encode("utf-8").replace(b"\n", newline)
    updated = before + BEGIN + newline * 2 + block + newline * 2 + END + after
    if updated != original:
        path.write_bytes(updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("verdict", type=Path)
    parser.add_argument("--metrics", "--state", action="append", type=Path, default=[],
                        help="additional routed JSON file (repeatable)")
    parser.add_argument("--write", type=Path, metavar="DATASHEET")
    args = parser.parse_args()
    try:
        table = render(args.verdict, args.metrics)
        if args.write:
            replace_block(args.write, table)
        else:
            sys.stdout.buffer.write((table + "\n").encode("utf-8"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
