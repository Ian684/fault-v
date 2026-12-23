"""A GDB session with the simulated chip through unmodified OpenOCD: python3 -I session.py <serve> <openocd> <gdb> <work> [half]
Builds demo.elf, drives GDB like a person at the prompt and checks every answer. Writes session.txt (all output) and session.json."""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
serve, openocd, gdb, work = (Path(p).resolve() for p in sys.argv[1:5])
half = sys.argv[5] if len(sys.argv) > 5 else "2"
work.mkdir(parents=True, exist_ok=True)
os.chdir(work)
CC = "riscv64-unknown-elf-"
subprocess.run([CC + "gcc", "-g", "-O0", "-march=rv32im_zicsr", "-mabi=ilp32", "-nostdlib", "-ffreestanding", "-fno-inline", "-T", HERE / "link.ld",
                HERE / "start.S", HERE / "demo.c", "-o", "demo.elf"], check=True)
subprocess.run([CC + "objcopy", "-O", "binary", "-j", ".text", "demo.elf", "text.bin"], check=True)
Path("port").unlink(missing_ok=True)
chip = subprocess.Popen([serve, "-", "port", half], stderr=open("serve.txt", "w"))
for _ in range(200):
    if Path("port").exists():
        break
    time.sleep(0.05)
port = Path("port").read_text().strip()
g = subprocess.Popen([gdb, "-q", "-nx", "demo.elf"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
log, checks, count = open("session.txt", "w"), [], 0


def send(command):
    global count
    count += 1
    g.stdin.write(command + "\n" + f"echo \\n@{count}@\\n\n")
    g.stdin.flush()


def answer():
    out = []
    timer = threading.Timer(25, g.kill)                                # nothing here takes longer
    timer.start()
    for line in g.stdout:
        if f"@{count}@" in line:
            break
        out.append(line)
    else:
        raise SystemExit("no answer: " + "".join(out)[-500:])
    timer.cancel()
    text = "".join(out).replace("(gdb) ", "")
    log.write(text)
    log.flush()
    return text


def do(command, *want):
    """Send one command; every pattern must be in the answer."""
    log.write(f"\n>>> {command}\n")
    send(command)
    text = answer()
    for w in want:
        checks.append({"command": command, "expect": w, "pass": re.search(w, text) is not None})
        if not checks[-1]["pass"]:
            print("MISSED", command, "|", w, "|", text[-300:])
    return text


try:
    for c in ("set pagination off", "set confirm off", "set width 0", "set architecture riscv:rv32", "set remotetimeout 60"):
        do(c)
    do(f'target extended-remote | {openocd} -s {openocd.parent.parent}/openocd/scripts -c "set PORT {port}" -f {HERE}/openocd.cfg', r"Remote debugging using")
    do("monitor reset halt")
    do("p/x $pc", r"= 0x0\b")
    do("load", r"Loading section \.text", r"Loading section \.data", r"Start address 0x0")
    do("compare-sections", r"\.text.*matched", r"\.data.*matched")
    do("p/x $misa", r"= 0x40901100")
    do("break main", r"Breakpoint 1 at")
    do("continue", r"Breakpoint 1, main")
    do("delete 1")
    do("print table", r"\{3, 1, 4, 1, 5, 9, 2, 6\}")
    do("print text", r'"fault-v debug"')
    do("print item", r"id = 7, level = -5, tag = \"ok\"")
    do("tbreak factorial if n == 3", r"Temporary breakpoint 2")
    do("continue", r"factorial \(n=3\)")
    do("backtrace", r"#0 .*n=3", r"#1 .*n=4", r"#2 .*n=5", r"#3 .*n=6", r"#4 .*main")
    do("finish", r"Value returned is \$\d+ = 6")
    do("up", r"factorial \(n=5\)")
    do("print result", r"= 173")
    do("set var table[0] = 10")
    do("print table[0]", r"= 10")
    do("set var item.level = 1234")
    do("set var item.tag[1] = 0x7a")
    do("print item", r"level = 1234, tag = \"oz\"")
    do("hbreak add_squares", r"Hardware assisted breakpoint 3")
    do("continue", r"Breakpoint 3, add_squares \(n=8\)")
    do("delete 3")
    pc = int(re.search(r"0x\w+", do("p/x $pc"))[0], 16)
    do("stepi")
    do("p/x $pc", rf"= {pc + 4:#x}\b")
    do("next")
    do("step")
    do("tbreak square")
    do("continue", r"square \(v=(10|1|4)\)")
    do("step")
    do("finish")
    line = next(i for i, v in enumerate((HERE / "demo.c").read_text().splitlines(), 1) if "return sum" in v)
    do(f"tbreak demo.c:{line}")
    do("continue", r"return sum")
    do("print sum", r"= 264")
    do("watch calls", r"Hardware watchpoint \d+: calls")
    old = int(re.search(r"= (\d+)", do("print calls"))[1])
    do("continue", r"Hardware watchpoint \d+: calls", rf"Old value = {old}", rf"New value = {old + 1}")
    do("continue", r"Hardware watchpoint \d+: calls", rf"Old value = {old + 1}", rf"New value = {old + 2}")
    do("info watchpoints", r"already hit")
    do("delete")
    do("rwatch item.id", r"Hardware read watchpoint")
    do("continue", r"Hardware read watchpoint \d+: item\.id", r"Value = \d+")
    do("delete")
    saved = do("info registers", r"\bra\b", r"\bt6\b", r"\bpc\b")
    for i, r in enumerate(["ra", "t0", "t1", "t2", "s1", "a2", "a3", "a4", "a5", "a6", "a7", "s2", "s11", "t3", "t4", "t5", "t6"]):
        old = re.search(rf"^{r}\s+(0x\w+)", saved, re.M)[1]
        do(f"set ${r} = {0x1234567 * (i + 3) & 0xffffffff:#x}")
        do(f"p/x ${r}", rf"= {0x1234567 * (i + 3) & 0xffffffff:#x}\b")
        do(f"set ${r} = {old}")
    do("p/x $mcycle")
    do("set $mscratch = 0xcafe0123")
    do("p/x $mscratch", r"= 0xcafe0123")
    do("dump binary memory back.bin 0 %d" % Path("text.bin").stat().st_size)
    checks.append({"command": "dump", "expect": "same bytes as the ELF file", "pass": Path("back.bin").read_bytes() == Path("text.bin").read_bytes()})
    do("monitor mdb 0x10000020 4")
    before = int(re.search(r"= (\d+)", do("print item.id"))[1])
    log.write("\n>>> continue, then Ctrl-C\n")                         # interrupt a running program
    send("continue")
    time.sleep(2)
    g.send_signal(signal.SIGINT)
    text = answer()
    checks.append({"command": "continue + Ctrl-C", "expect": "SIGINT", "pass": "SIGINT" in text})
    after = int(re.search(r"= (\d+)", do("print item.id"))[1])
    checks.append({"command": "ran in between", "expect": "item.id grew", "pass": after > before + 10})
    do("print result == 264 || result == 720", r"= 1")
    do("break factorial if n == 1")
    do("continue", r"factorial \(n=1\)")
    do("backtrace 3", r"#2 ")
    do("delete")
    do("monitor reset halt")
    do("maintenance flush register-cache")
    do("stepi")
    do("p/x $pc", r"= 0x4\b")
    do("break main")
    do("continue", r"Breakpoint \d+, main")
    do("detach", r"detached")
finally:
    try:
        g.stdin.write("quit\n")
        g.stdin.close()
        g.wait(20)
    except Exception:
        g.kill()
    try:
        chip.wait(10)
    except subprocess.TimeoutExpired:
        chip.kill()
errors = [v for v in Path("openocd.log").read_text(errors="replace").splitlines() if v.startswith("Error")]
result = {"checks": len(checks), "passed": sum(c["pass"] for c in checks), "openocd_errors": errors, "missed": [c for c in checks if not c["pass"]],
          "chip": Path("serve.txt").read_text().strip()}
Path("session.json").write_text(json.dumps(result, indent=1))
print(json.dumps(result))
sys.exit(result["passed"] != result["checks"])
