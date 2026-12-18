"""Trace contract v1 functional bins. Accept a receipt, trace directory or individual traces."""
import json
import sys
from collections import defaultdict
from pathlib import Path

OPS = {3:"load", 0x23:"store", 0x63:"branch", 0x67:"jalr", 0x33:"alu",
       0x13:"imm", 0x37:"lui", 0x17:"auipc", 0x6f:"jal", 15:"fence", 11:"custom"}
CORNERS = {0:"zero", 1:"one", 0xffffffff:"minus1", 0x80000000:"min", 0x7fffffff:"max"}
CSRS = {0x300,0x301,0x304,0x305,0x306,0x30a,0x310,0x31a,0x320,0x7c0,
        0xb00,0xb80,0xb02,0xb82,0xc00,0xc01,0xc02,0xc80,0xc81,0xc82,
        *range(0x323,0x345), *range(0x3a0,0x3a4), *range(0x3b0,0x3c0),
        *range(0xf11,0xf16), *(base+i for base in (0xb00,0xb80,0xc00,0xc80) for i in range(3,32))}
CPU = ("FETCH DECODE ALU_EXEC ALU_WB ADDR_EXEC MEM_CHECK LOAD_WAIT LOAD_WB STORE_WAIT "
       "BR_EXEC BR_COMMIT JUMP_EXEC JUMP_COMMIT FENCE_COMMIT HALTED CUSTOM_START CUSTOM_WAIT "
       "CUSTOM_COMMIT CUSTOM_ACC_READ MUL_A MUL_B MUL_C").split()
SEQ = "IDLE FILL POS1 POS2 START WAIT DENSE ERR CHK CINIT CDRAIN ABORTW INCHK".split()
FEED = "accept issue write abort available input".split()
COMMAND = "EPOCH INPUT RUN RELEASE".split()
ERROR = "- STALE OVERWRITE ALIGN ENGINE BADCMD".split()
ENGINE = "- LENGTH RANGE OVERLAP".split()
BINS = {
    "class": {*OPS.values(), "mul","div","csr","mret","wfi","ecall","ebreak"},
    "operand": {f"{k}/{c}" for k in "alu imm mul div branch jalr load store custom csr".split()
                for c in [*CORNERS.values(), "other"]},
    "csr_read": {f"{a:03x}" for a in CSRS},
    "csr_write": {f"{a:03x}" for a in CSRS if a < 0xc00},
    "trap": {*range(9),11}, "irq": {3,7,11}, "claim": set(range(1,9)),
    "nest": {"depth>=2"}, "priv": {"M>U","U>M"}, "custom": set(range(12)),
    "pmp": {f"{m}/{a}/{o}" for m in ("no-match","TOR","NA4","NAPOT")
            for a in "XRW" for o in ("allow","deny")},
    "hazard": {"RAW1","RAW2","load-use","WAW","acc-use"},
    "command": set(COMMAND), "error": set(ERROR[1:]), "engine_error": set(ENGINE[1:]),
    "cpu_state": set(CPU), "seq_state": set(SEQ), "feed": set(FEED),
}


def rows(path):
    for i, line in enumerate(path.read_text().splitlines()):
        fields = line.split()
        if len(fields) != 19 or int(fields[0]) != i:
            raise ValueError(f"{path}:{i+1}: malformed trace")
        yield [int(v, 10 if j in (0,4) else 16) if "x" not in v.lower() else -1
               for j,v in enumerate(fields[:-1])] + fields[-1:]


def pmp(csr, addr, access, machine, fault, hits):
    """Only credit denials consistent with an actual access fault, never a bus error alone."""
    w, lo, mode, allow = addr >> 2, 0, "no-match", machine
    for i in range(16):
        cfg = (csr[0x3a0+i//4] >> (8*(i%4))) & 255
        a = cfg >> 3 & 3
        y = csr[0x3b0+i]
        mask = y ^ (y+1)
        if (False, lo <= w < y, w == y, (w & ~mask) == (y & ~mask))[a]:
            mode = ("OFF","TOR","NA4","NAPOT")[a]
            allow = (machine and not cfg & 128) or bool(cfg & (1 << "RWX".index(access)))
            break
        lo = y
    if allow != fault:
        hits["pmp"].add(f"{mode}/{access}/{'allow' if allow else 'deny'}")


def trace(path, hits):
    regs, csr, stack = [0]*32, defaultdict(int), []
    prev, producer, priv = 0, "", 3
    count = 0
    for _,pc,ins,p,rd,val,addr,rm,wm,data,wdata,trap,cause,_,tval,irq,ic,halt,writes in rows(path):
        count += 1
        if p != priv:
            hits["priv"].add("M>U" if p == 0 else "U>M")
        priv = p
        op, f, r1, r2 = ins & 127, ins >> 12 & 7, ins >> 15 & 31, ins >> 20 & 31
        if not irq and pc < 0x4000:
            pmp(csr, pc, "X", p == 3, trap and cause == 1, hits)
        if rm or wm or (trap and cause in (5,7)):
            status = csr[0x300]
            machine = p == 3 and not (status & (1<<17) and not status & 0x1800)
            a = tval if trap else addr
            if not trap or not a % (1 << (f & 3)):
                pmp(csr, a, "R" if rm or cause == 5 else "W", machine, bool(trap), hits)
        if rm == 15 and addr == 0x0c200004 and data > 0:
            hits["claim"].add(data)
        # The command store receives its response only after cmd_ready.
        if wm == 15 and addr == 0x20001400 and wdata >= 0:
            hits["command"].add(COMMAND[wdata >> 20 & 3])
        if rm == 15 and addr == 0x20001800 and data >= 0 and data & 4:
            err = data >> 4 & 7
            hits["error"].add(ERROR[err])
            if err == 4:
                hits["engine_error"].add(ENGINE[data >> 8 & 7])
        if irq or trap:
            if not halt:
                stack.append(bool(irq))
                hits["irq" if irq else "trap"].add(ic & 0x7fffffff if irq else cause)
                if sum(stack) >= 2:
                    hits["nest"].add("depth>=2")
            if ins in (0x73,0x100073) and cause in (3,8,11):
                hits["class"].add("ecall" if ins == 0x73 else "ebreak")
            prev = 0
        else:
            kind = OPS.get(op)
            if op == 0x33 and ins >> 25 == 1:
                kind = "mul" if f < 4 else "div"
            if op == 0x73:
                kind = "csr" if f else {0x30200073:"mret",0x10500073:"wfi"}[ins]
            if kind == "mret" and stack:
                stack.pop()
            hits["class"].add(kind)
            src = []
            if op in (3,0x23,0x63,0x67,0x13,0x33,11) or (kind == "csr" and f < 4):
                src.append(r1)
            if op in (0x23,0x63,0x33,11):
                src.append(r2)
            if kind == "custom":
                custom = 4*(ins >> 25)+f
                hits["custom"].add(custom)
                if custom in (4,5):
                    if prev and prev == rd:
                        hits["hazard"].add("acc-use")
                    src.append(ins >> 7 & 31)
            if kind == "csr":
                a = f"{ins >> 20:03x}"
                if f & 3 != 1 or rd:
                    hits["csr_read"].add(a)
                if writes.startswith(a+"="):
                    hits["csr_write"].add(a)
            for r in src:
                if regs[r] >= 0:
                    hits["operand"].add(kind+"/"+CORNERS.get(regs[r],"other"))
            if prev:
                if prev == rd:
                    hits["hazard"].add("WAW")
                if prev in src and producer == "load":
                    hits["hazard"].add("load-use")
                for j,r in enumerate(src[:2]):
                    if r == prev:
                        hits["hazard"].add(f"RAW{j+1}")
            if rd:
                regs[rd] = val
            prev, producer = rd, kind
        if writes != "-":
            for item in writes.split(","):
                key, value = item.split("=")
                csr[int(key,16)] = int(value,16)
    if not count:
        raise ValueError(f"empty trace {path}")
    return count


def monitor(path, hits):
    with path.open() as stream:
        for line in stream:
            if line.startswith("STATE "):
                _,cpu,seq,flags = line.split()
                hits["cpu_state"].add(CPU[int(cpu)])
                hits["seq_state"].add(SEQ[int(seq)])
                hits["feed"].update(k for k,b in zip(FEED,flags) if b=="1")
            elif line.startswith("TERMINAL "):
                hits["cpu_state"].add(CPU[int(line.split()[1])])
            elif line.startswith("CMD "):
                hits["command"].add(COMMAND[int(line.split()[1])])
            elif line.startswith("ERR "):
                _,err,sub = line.split()
                hits["error"].add(ERROR[int(err)])
                if err == "4":
                    hits["engine_error"].add(ENGINE[int(sub)])


def report(paths):
    hits = defaultdict(set)
    events = images = 0
    for path in paths:
        if path.is_file():
            traces = [path]
        elif (path/"meta.json").exists() and "images" in (meta := json.loads((path/"meta.json").read_text())):
            traces = []
            for batch,names in meta["images"].items():
                monitor(path/batch/"sim.log", hits)
                traces.extend(path/batch/(n+".trace") for n in names)
        else:
            traces = sorted(path.glob("*.trace"))
            if (path/"sim.log").exists():
                monitor(path/"sim.log", hits)
        for file in traces:
            events += trace(file,hits)
            images += 1
    if not images:
        raise ValueError("no traces")
    lines = [f"{images} images, {events} events", "group | hit/total | unhit", "---|---|---"]
    for group,bins in BINS.items():
        if hits[group] - bins:
            raise ValueError((group,hits[group]-bins))
        missing = " ".join(map(str,sorted(bins-hits[group])))
        lines.append(f"{group} | {len(hits[group])}/{len(bins)} | {missing or '-'}")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    print(report(list(map(Path,sys.argv[1:]))),end="")
