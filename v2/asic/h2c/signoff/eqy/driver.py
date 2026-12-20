"""H2C functional-mode comparison inside a fresh /job in LibreLane."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

TOP = "fault_v_h2c_top"
FUNCTIONAL = set("""clk reset_n uart_rx gpio_in uart_tx running boot_error trap_seen gpio_out
debug_status fault_pc fault_addr trap_cause wbs_cyc_i wbs_stb_i wbs_we_i wbs_sel_i
wbs_adr_i wbs_dat_i wbs_ack_o wbs_dat_o""".split())
SCAN = {"scan_enable_0": "input", **{f"scan_{direction}_{i}": port
        for direction, port in (("in", "input"), ("out", "output")) for i in range(8)}}
PHYSICAL = re.compile(
    r"^[ \t]*sky130_fd_sc_hd__(decap_(?:3|4|6|8|12)|fill_[12]|tapvpwrvgnd_1|diode_2)\s+[^;]+;",
    re.M)
SEQ = 5


def prepare_gate(raw, bad):
    """OpenROAD flat, non-ANSI nl view. Keep all functional fanout unchanged."""
    header = re.search(rf"\bmodule\s+{TOP}\s*\(([^;]*)\)\s*;", raw)
    if not header or raw.count("endmodule") != 1 or "eqy_boot_internal" in raw:
        raise ValueError("expected a flat H2C nl view")
    ports = [p.strip() for p in header[1].split(",")]
    if len(set(ports)) != len(ports) or set(ports) not in (FUNCTIONAL, FUNCTIONAL | SCAN.keys()):
        raise ValueError(f"unexpected H2C interface: {set(ports) ^ FUNCTIONAL}")
    body = raw[header.end():]
    counts = Counter(PHYSICAL.findall(body))
    body = PHYSICAL.sub("", body)
    scan = "scan_enable_0" in ports
    if scan:
        for pin, direction in SCAN.items():
            decl = rf"\b{direction}\s+{pin}\s*;"
            tie = f"assign {pin} = 1'b0;" if direction == "input" else ""
            body = re.sub(rf"\bwire\s+{pin}\s*;", "", body)
            body, n = re.subn(decl, f"wire {pin}; {tie}", body)
            if n != 1:
                raise ValueError(f"expected scalar {direction} {pin}")
    # Separate the observable output from the internal net on both runs.
    body, n = re.subn(r"\boutput\s+boot_error\s*;", "", body)
    if n != 1:
        raise ValueError("missing boot_error output")
    body = re.sub(r"(?<![\\.$\w])boot_error(?![\w$])", "eqy_boot_internal", body)
    body = re.sub(r"\bwire\s+eqy_boot_internal\s*;", "", body)
    keep = ", ".join(p for p in ports if p in FUNCTIONAL)
    gate = raw[:header.start()] + f"module {TOP}({keep});\noutput boot_error;\nwire eqy_boot_internal;\n"
    gate += f"assign boot_error = {'~' if bad else ''}eqy_boot_internal;\n" + body
    return gate, dict(scan=scan, stripped=counts)


def generate(out, case, netlist, files, lib, bb, slang):
    if case not in ("h2c_rtl", "h2c_rtl_bad"):
        raise ValueError(case)
    gate, counts = prepare_gate(netlist.read_text(), case.endswith("_bad"))
    (out / "gate.v").write_text(gate)
    (out / "counts.json").write_text(json.dumps(counts, indent=2))
    script = f"""# gate.v prepared from {netlist}
plugin -i {slang}
read_slang --top {TOP} -DPDK_sky130A -DSCL_sky130_fd_sc_hd -D__librelane__ -D__pnr__ {' '.join(map(str, files))}
synth -flatten -noabc -top {TOP}
select -assert-count 18 t:sky130_sram*
expose -evert t:sky130_sram*
splitnets
async2sync
opt_clean
check -assert
rename {TOP} gold
design -stash gold
read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {bb} gate.v
hierarchy -check -top {TOP}
select -assert-count 18 t:sky130_sram*
expose -evert t:sky130_sram*
flatten
async2sync
opt_clean
check -assert
rename {TOP} gate
design -copy-from gold -as gold gold
equiv_make gold gate equiv
hierarchy -top equiv
opt_clean
# Record the output comparator itself. Its inputs can have internal aliases.
select -set boot_cmp equiv/w:boot_error %ci1 equiv/t:$equiv %i
select -assert-count 1 @boot_cmp
select -write boot_cell.txt @boot_cmp
tee -o status_make.txt equiv_status
equiv_simple -seq {SEQ}
tee -o status_simple.txt equiv_status
equiv_induct -seq {SEQ}
tee -o status_final.txt equiv_status
"""
    (out / "equiv.ys").write_text(script)


def prepare(case, path):
    design = Path("/work/design_h2c")
    cfg = design / "runs/h2c_s4/06-yosys-synthesis/config.json"
    manifest = design / "source_identity_h2c_s4.sha256"
    config = json.loads(cfg.read_text())
    files = list(map(Path, config["VERILOG_FILES"]))
    bb = design / "macros/blackbox.v"
    if config["DESIGN_NAME"] != TOP or bb not in files or design / f"asic/h2c/rtl/{TOP}.sv" not in files:
        raise ValueError("wrong synthesis configuration")
    lib = Path(config["PDK_ROOT"]) / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
    slang = next(Path("/nix/store").glob("*-yosys-slang/share/yosys/plugins/slang.so"))
    netlist = (Path("/work") / path).resolve()
    if not netlist.is_relative_to("/work/ppa/h2c") or "\n" in path:
        raise ValueError("expected a netlist under /work/ppa/h2c/")
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [cfg, manifest, slang, lib, netlist, *files]}
    Path("inputs.json").write_text(json.dumps(inputs, indent=2))
    identity = {design / name: sha for sha, name in
                (line.split() for line in manifest.read_text().splitlines())}
    for p in files:
        if identity.get(p) != inputs[str(p)]:
            raise ValueError(f"staged source differs from h2c_s4: {p}")
    if inputs[str(lib)] != "8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135":
        raise ValueError("unexpected Liberty")
    generate(Path("."), case, netlist, files, lib, bb, slang)


def status(stage, folder=Path(".")):
    path = folder / f"status_{stage}.txt"
    text = path.read_text() if path.exists() else ""
    m = re.search(r"Found (\d+) \$equiv cells in equiv:\s+Of those cells (\d+) are proven and (\d+) are unproven", text)
    counts = dict(zip(("total", "proven", "unproven"), map(int, m.groups()))) if m else None
    cells = re.findall(r"Unproven \$equiv (\S+): (\S+) (\S+)", text)
    return counts, cells


def evaluate(case, rc, final, cells, comparator):
    target = any(f"equiv/{name}" == comparator for name, _, _ in cells)
    valid = (rc == 0 and final and final["total"] > 0 and
             final["total"] == final["proven"] + final["unproven"])
    verdict = "ERROR"
    if valid:
        verdict = "PASS" if not final["unproven"] else "OPEN"
        if case.endswith("_bad"):
            verdict = "CONTROL_DETECTED" if target and final["unproven"] else "CONTROL_MISSED"
    return verdict, target


def main(case, path):
    start = time.monotonic()
    prepare(case, path)
    with open("yosys.log", "w") as log:
        rc = subprocess.run(["yosys", "-q", "-l", "yosys_full.log", "equiv.ys"],
                            stdout=log, stderr=subprocess.STDOUT).returncode
    final, cells = status("final")
    selection = Path("boot_cell.txt")
    comparator = selection.read_text().strip() if selection.exists() else ""
    verdict, target = evaluate(case, rc, final, cells, comparator)
    summary = dict(case=case, rc=rc, seq=SEQ, seconds=time.monotonic()-start,
                   make=status("make")[0], simple=status("simple")[0], final=final,
                   unproven_sample=[(a, b) for _, a, b in cells[:200]],
                   boot_error_cell=comparator, boot_error_unproven=target, verdict=verdict)
    Path("summary.json").write_text(json.dumps(summary, indent=2))
    print(verdict, final)
    return 0 if verdict in ("PASS", "CONTROL_DETECTED") else 2


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
