"""The approved pin map (pinmap.csv) against the wrapper RTL and the power-on pad modes. Exit code 0 when all three agree on every pad.

  python check_pinmap.py [--self-test]      the self-test changes one thing at a time and each change must be found
"""
import csv
import io
import re
import sys
from pathlib import Path

H = Path(__file__).parent
NAMES = {"boot_error": ["boot_error"], "running": ["running"], "gpio_out": [f"gpio_out[{i}]" for i in (3, 2, 1, 0)], "tx": ["uart_tx"]}
MODES = {"0403": "input", "0c01": "input pull-down", "0801": "input pull-up", "1808": "output"}


def bits(text):
    """Pads 37..0 of a Verilog concatenation, returned in ascending order."""
    out = []
    for part in text.split(","):
        n = re.fullmatch(r"(\d+)'([bh])([0-9a-f]+)", part.strip())
        out += list(f"{int(n[3], 2 if n[2] == 'b' else 16):0{int(n[1])}b}") if n else NAMES[part.strip()]
    assert len(out) == 38, len(out)
    return out[::-1]


def check(table, rtl, modes):
    bad, rows = [], list(csv.DictReader(io.StringIO(table)))
    pads = [r for r in rows if r["port"].startswith("mprj_io[")]
    if [r["port"] for r in pads] != [f"mprj_io[{i}]" for i in range(38)] or len(rows) != 40 or {r["status"] for r in rows} != {"APPROVED"}:
        return ["rows, order or status"]
    drive = bits(re.search(r"assign io_out = \{(.*?)\};", rtl)[1])
    oeb = bits(re.search(r"assign io_oeb = active \? \{(.*?)\} : \{38\{1'b1\}\};", rtl)[1])
    reads = {int(i): "uart_rx" for i in re.findall(r"\.uart_rx\(io_in\[(\d+)\]\)", rtl)}
    hi, lo = map(int, re.search(r"\.gpio_in\(io_in\[(\d+):(\d+)\]\)", rtl).groups())
    reads.update({i: f"gpio_in[{i - lo}]" for i in range(lo, hi + 1)})
    value = dict(re.findall(r"`define (GPIO_MODE_\w+)\s+13'h([0-9a-f]{4})", modes))
    start = {int(i): MODES[value[m]] for i, m in re.findall(r"`define USER_CONFIG_GPIO_(\d+)_INIT\s+`(GPIO_MODE_\w+)", modes)}
    for i, r in enumerate(pads):
        out = r["wrapper_direction"] == "output"
        want = "output" if out else "input pull-up" if i == 8 else "input pull-down" if i >= 10 else "input"
        ok = (r["oeb_reset"] == "1" and r["oeb_active"] == oeb[i] == ("0" if out else "1") and drive[i] == (r["signal"] if out else "0")
              and (out or r["signal"] == reads.get(i, r["signal"])) and (r["signal"] in reads.values()) == (i in reads)
              and start.get(i) == (None if i < 5 else want))
        if not ok:
            bad.append(f"pad {i}: {r['signal']} {r['wrapper_direction']}, RTL drives {drive[i]} with OEB {oeb[i]}, starts as {start.get(i)}")
    return bad


files = [(H / p).read_text(encoding="utf-8") for p in ("pinmap.csv", "rtl/user_project_wrapper.v", "wrapper/user_defines.v")]
bad = check(*files)
if "--self-test" in sys.argv:
    for n, old, new in ((0, "mprj_io[9],uart_tx", "mprj_io[9],running"), (0, "gpio_in[0],input,1,1", "gpio_in[1],input,1,1"), (0, "APPROVED,mprj_io[3]", "DRAFT,mprj_io[3]"),
                        (1, "gpio_out, 2'b0, tx", "gpio_out, 1'b0, tx, 1'b0"), (1, "6'b0, 2'b11", "6'b1, 2'b11"), (1, "uart_rx(io_in[8])", "uart_rx(io_in[7])"),
                        (2, "GPIO_8_INIT  `GPIO_MODE_MGMT_STD_INPUT_PULLUP", "GPIO_8_INIT  `GPIO_MODE_MGMT_STD_INPUT_NOPULL"), (2, "13'h1808", "13'h0801")):
        changed = list(files)
        assert old in files[n], old
        changed[n] = files[n].replace(old, new, 1)
        if not check(*changed):
            bad.append(f"self-test: not found: {new}")
print("\n".join(bad) or "OK 38 pads: pinmap.csv = wrapper RTL = power-on pad modes")
sys.exit(bool(bad))
