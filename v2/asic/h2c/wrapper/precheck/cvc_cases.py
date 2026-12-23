"""cvc_cases.py <precheck output dir> <result dir>: does the electrical rule check find real faults, and what are its findings on our wrapper? (WSL)

Uses ChipFoundry's own scripts (run_cvc, run_oeb_check, unchanged) and the netlist that precheck.sh extracted from the signed GDS.
The SRAM macros are black boxes in that netlist, so nothing drives their data outputs and the official supply file reports every input behind them
as floating. Cases:
  erc_official      official supply file, all findings listed instead of 100 per circuit: the floating nets must be the macro outputs that feed another
                    cell, all of them, plus nets inside those cells (outputs of a read port that the design does not use end at the macro)
  erc_declared      the same with the macro outputs declared as driven (0 to 1.8 V): must be clean
  erc_no_driver, erc_swapped_supply              controls, one fault each in the netlist of erc_declared: must be found
  oeb_official      the OEB check with the approved pad modes: must be clean
  oeb_stuck_high, oeb_no_output, oeb_wrong_mode  controls, one fault each in netlist or pad modes: must be found
Exit 0 only when every case ends as written here."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

TOP, SRAM = "user_project_wrapper", "sky130_sram_2kbyte_1rw1r_32x512_8"
src, res = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
be = Path.home()/"fv2_tools/src/mpw_precheck_chipfoundry/src/cf_precheck/be_checks"
text = gzip.open(src/f"lvs/outputs/reports/{TOP}.gds.spice.gz", "rt").read()
lines = re.sub(r"\n\+", " ", text).splitlines()  # one line per element
start = next(i for i, x in enumerate(lines) if x.startswith(f".subckt {TOP} "))
ports = next(x for x in lines if x.startswith(f".subckt {SRAM} ")).split()[2:]
cells = [(i, x.split()) for i, x in enumerate(lines[start:], start) if x.startswith("X")]
macros = [w for _, w in cells if w[-1] == SRAM]
outputs = {net for w in macros for port, net in zip(ports, w[1:-1], strict=True) if re.match(r"dout[01]\[", port)}
used = outputs & {n for _, w in cells if w[-1] != SRAM for n in w[1:-1]}
behind = {w[0] for _, w in cells if w[-1] != SRAM and not used.isdisjoint(w[1:-1])}
subckt = {x.split()[1]: x.split()[2:] for x in lines if x.startswith(".subckt ")}


def driver(net):
    """line, words and output position of the only cell that drives a top-level net from pin X, Y or HI/LO"""
    hits = [(i, w, k) for i, w in cells if w[-1] != SRAM for k, n in enumerate(w[1:-1], 1)
            if n == net and subckt[w[-1]][k-1] in ("X", "Y", "HI", "LO")]
    assert len(hits) == 1, (net, hits)
    return hits[0]


def edited(i, words):
    return "\n".join(lines[:i]+([" ".join(words)] if words else [])+lines[i+1:])+"\n"


def pin(words, name, net):
    k = subckt[words[-1]].index(name)+1
    return [*words[:k], net, *words[k+1:]]


some_output = next(n for n in macros[0][1:-1] if n in outputs)
load = next((i, w) for i, w in cells if w[-1].startswith("sky130_fd_sc_hd__buf_") and some_output in w)  # the first buffer behind a macro
second = next(n for n, p in zip(load[1][1:-1], subckt[load[1][-1]]) if p == "X")
i9, w9, _ = driver("io_oeb[9]")
i12, w12, _ = driver("io_out[12]")
isw, wsw = next((i, w) for i, w in cells if w[-1].startswith("sky130_fd_sc_hd__inv_"))
swapped = pin(pin(wsw, "VPWR", "vssd1"), "VGND", "vccd1")
declared = f"*({SRAM})/dout0[31:0] input min@0.0 max@1.8\n*({SRAM})/dout1[31:0] input min@0.0 max@1.8\n"
modes = (src/"project/verilog/rtl/user_defines.v").read_text()
wrong = re.sub(r"(USER_CONFIG_GPIO_10_INIT\s+)`\w+", r"\1`GPIO_MODE_USER_STD_OUTPUT", modes)
assert wrong != modes
stuck = pin(w9, "A", "vccd1")
cases = {  # script, netlist or None, supply lines, pad modes, what was changed
    "erc_official": ("run_cvc", None, "", None, "nothing"),
    "erc_declared": ("run_cvc", None, declared, None, "macro outputs declared as driven"),
    "erc_no_driver": ("run_cvc", edited(load[0], None), declared, None, f"{load[1][0]} removed, so {second} has no driver"),
    "erc_swapped_supply": ("run_cvc", edited(isw, swapped), declared, None, f"supply and ground of {wsw[0]} swapped"),
    "oeb_official": ("run_oeb_check", None, "", None, "nothing"),
    "oeb_stuck_high": ("run_oeb_check", edited(i9, stuck), "", None, f"input of {w9[0]} tied to vccd1, so the enable of output pad 9 never goes low"),
    "oeb_no_output": ("run_oeb_check", edited(i12, None), "", None, f"{w12[0]} removed, so output pad 12 has no driver"),
    "oeb_wrong_mode": ("run_oeb_check", None, "", wrong, "input pad 10 declared as an output"),
}


def run(name):
    script, netlist, supply, pads, change = cases[name]
    d = res/name
    shutil.rmtree(d, ignore_errors=True)
    for x in ("tmp", "logs", "reports", "project/verilog/rtl"):
        (d/x).mkdir(parents=True)
    with gzip.open(d/f"reports/{TOP}.gds.spice.gz", "wt", compresslevel=3) as f:
        f.write(netlist or text)
    (d/f"tmp/cvc.power.{TOP}").write_text((be/f"tech/sky130A/cvc.power.{TOP}").read_text()+supply)
    rc = (be/"tech/sky130A/cvcrc").read_text()
    if script == "run_cvc":
        assert "CVC_CIRCUIT_ERROR_LIMIT = '100'" in rc
        rc = rc.replace("CVC_CIRCUIT_ERROR_LIMIT = '100'", "CVC_CIRCUIT_ERROR_LIMIT = '0'")  # 0: list all
    (d/"tmp/cvcrc").write_text(rc)
    (d/"project/verilog/rtl/user_defines.v").write_text(pads or modes)
    env = os.environ | dict(PATH=f"{res}/bin:{os.environ['PATH']}", LVS_ROOT=str(be), PDK="sky130A", PDK_ROOT="/none", UPRJ_ROOT=str(d/"project"), WORK_ROOT=str(d/"tmp"),
                            LOG_ROOT=str(d/"logs"), SIGNOFF_ROOT=str(d/"reports"), TOP_LAYOUT=TOP, LAYOUT_FILE="none", EXTRACT_FLATGLOB="", LC_ALL="C")
    with open(d/"logs/console.txt", "w") as f:
        r = dict(changed=change, exit=subprocess.run(["bash", be/script, "--noextract"], env=env, cwd=d, stdout=f, stderr=subprocess.STDOUT, check=False).returncode)
    log = (d/("logs/cvc.log" if script == "run_cvc" else "logs/cvc.oeb.log")).read_text()
    assert len(re.findall(r"^CVC: End:", log, re.M)) == 1, name
    if script == "run_cvc":
        counts = {k.strip(): int(n) for k, n in re.findall(r"^CVC: ([^:]+):\s+(\d+)$", log.split("CVC: Error Counts")[-1], re.M)}
        r["total"], r["findings"] = counts["Total"], {k: n for k, n in counts.items() if n and k != "Total"}
        listed = gzip.open(d/"reports/cvc.error.gz", "rt").read()
        floating = listed.split("! Checking mos floating input errors:")[1].split("! Finished")[0]
        r["floating_nets"] = sorted(set(re.findall(r"^G: /?(\S+)", floating, re.M)))
    else:
        r["messages"] = re.findall(r"^(?:GPIO .*|No warnings or errors detected)$", (d/"reports/cvc.oeb.report").read_text(), re.M)
    return r


(res/"bin").mkdir(parents=True, exist_ok=True)
for link, target in (("awk", "/usr/bin/gawk"), ("cvc_rv", Path.home()/"fv2_asic/cvc/bin/cvc_rv")):
    (res/"bin"/link).unlink(missing_ok=True)
    (res/"bin"/link).symlink_to(target)
with ThreadPoolExecutor(4) as pool:
    out = dict(zip(cases, pool.map(run, cases)))
o = out["erc_official"]
nets = set(o["floating_nets"])
o.update(floating_nets=len(nets), on_macro_outputs=len(nets & used), used_macro_outputs_missing=sorted(used-nets),
         inside_the_cells_behind_them=sum(n.split("/")[0] in behind for n in nets-used), elsewhere=sorted(n for n in nets-used if n.split("/")[0] not in behind))
good = {
    "erc_official": o["exit"] == 4 and not o["elsewhere"] and not o["used_macro_outputs_missing"] and set(o["findings"]) == {"HI-Z Inputs"},
    "erc_declared": out["erc_declared"]["exit"] == 0 and out["erc_declared"]["total"] == 0,
    "erc_no_driver": out["erc_no_driver"]["exit"] == 4 and out["erc_no_driver"]["floating_nets"] == [second],
    "erc_swapped_supply": out["erc_swapped_supply"]["exit"] == 4 and out["erc_swapped_supply"]["total"] > 0,
    "oeb_official": out["oeb_official"]["exit"] == 0 and out["oeb_official"]["messages"] == ["No warnings or errors detected"],
    "oeb_stuck_high": out["oeb_stuck_high"]["exit"] == 4 and any(re.match(r"GPIO +9: Warning: user oeb is always high", m) for m in out["oeb_stuck_high"]["messages"]),
    "oeb_no_output": out["oeb_no_output"]["exit"] == 6 and any(re.match(r"GPIO 12: ERROR: missing user output", m) for m in out["oeb_no_output"]["messages"]),
    "oeb_wrong_mode": out["oeb_wrong_mode"]["exit"] == 6 and any(re.match(r"GPIO 10: ERROR: user input connection to user output", m) for m in out["oeb_wrong_mode"]["messages"]),
}
for k, v in out.items():
    v["as_expected"] = bool(good[k])
report = dict(sram_macros=len(macros), macro_output_nets=len(outputs), macro_output_nets_used=len(used), cells=len(cells), cases=out, all_as_expected=all(good.values()))
(res/"cases.json").write_text(json.dumps(report, indent=1)+"\n")
print(json.dumps(report, indent=1))
sys.exit(not report["all_as_expected"])
