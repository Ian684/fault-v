"""Replay the management happy path with immediate stream service. No C or RTL execution."""
from collections import deque
import re

from hex2c import HERE, words


def check(actual, expected):
    if actual != expected:
        raise ValueError(f"got {actual!r}, expected {expected!r}")


def replay(source):
    spec = (HERE.parents[1] / "asic/h2c/wishbone.md").read_text(encoding="utf8")
    base = int(re.search(r"base `(0x[\da-fA-F_]+)`", spec)[1], 16)
    rows = re.findall(r"^\| (0x\w+) \| (\w+) \| ([^|]+) \|", spec, re.M)
    registers = {base + int(off, 16): (name, access) for off, name, access in rows}
    constants = {key: int(value, 16) for key, value in re.findall(
        r"\b([A-Z_]+)\s+(?:= )?(0x[\da-fA-F]+)[uU]?\b", source)}
    check(constants["WB_BASE"], base)
    # Check the actual access sites too, including swaps of two valid names.
    # This deliberately recognizes only main.c's simple REG expressions.
    sites = re.findall(r"REG\(([A-Z_]+)\)\s*(?:=(?!=)\s*([^;]+);)?", source)
    check(sites, [
        ("STATUS", ""),  # finish
        ("STATUS", ""), ("LEVEL", ""),  # wait_level
        ("STREAM_IN", "sample(i + j)"), ("LEVEL", ""), ("STREAM_OUT", ""),
        ("LEVEL", ""), ("STATUS", ""),  # stream_test
        ("ID", ""), ("CTRL", ""), ("STATUS", "0x30"), ("CTRL", "1"),
        ("STATUS", ""), ("LOAD_ADDR", "DMEM"), ("LOAD_DATA", "1"),
        ("LOAD_ADDR", ""), ("LOAD_ADDR", "0"), ("LOAD_DATA", "image[i]"),
        ("LOAD_ADDR", ""), ("STATUS", ""), ("CTRL", "3"), ("STATUS", ""),
    ])

    def access(key, direction):
        addr = constants["WB_BASE"] + constants[key]
        name, mode = registers.get(addr, ("unmapped", ""))
        if name != key or direction not in mode:
            raise ValueError(f"{direction} {key} at {addr:#010x} maps to {name} {mode}")

    image = words(HERE / "stream.hex")
    memory, fifo = {}, deque()
    ctrl = pointer = 0
    flags = 0x30  # seed stale flags to exercise W1C

    def read(key):
        access(key, "R")
        if key == "STREAM_OUT":
            return fifo.popleft()
        return {"ID": 0x46563201, "CTRL": ctrl, "LOAD_ADDR": pointer,
                "STATUS": flags | int(ctrl == 3), "LEVEL": len(fifo) << 8}[key]

    def write(key, value):
        nonlocal ctrl, pointer, flags
        access(key, "W")
        if key == "STATUS":
            check(value & ~0x30, 0)
            flags &= ~value
        elif key == "CTRL":
            check((ctrl, value) in ((0, 1), (1, 3)), True)
            ctrl = value
        elif key in ("LOAD_ADDR", "LOAD_DATA"):
            check(ctrl, 1)
            if key == "LOAD_ADDR":
                pointer = value
            check(pointer % 4, 0)
            check(0 <= pointer < 0x4000 or 0x10000000 <= pointer < 0x10004000, True)
            if key == "LOAD_DATA":
                memory[pointer] = value
                pointer += 4
        elif key == "STREAM_IN":
            check(ctrl, 3)
            check(len(fifo) < 4, True)
            fifo.append((value + memory[0x10000000]) & 0xffffffff)

    check(read("ID"), constants["FV_ID"])
    check(read("CTRL"), 0)
    write("STATUS", 0x30)
    write("CTRL", 1)
    check(read("STATUS"), 0)
    write("LOAD_ADDR", constants["DMEM"])
    write("LOAD_DATA", 1)
    check(read("LOAD_ADDR"), 0x10000004)
    write("LOAD_ADDR", 0)
    for word in image:
        write("LOAD_DATA", word)
    check(read("LOAD_ADDR"), len(image) * 4)
    check(tuple(memory[i * 4] for i in range(len(image))), image)
    check(read("STATUS"), 0)
    write("CTRL", 3)
    check(read("STATUS"), 1)
    for i in range(0, 64, 4):
        batch = [0xffffffff - j * 0x01020305 for j in range(i, i + 4)]
        for value in batch:
            check(read("STATUS"), 1)
            check(read("LEVEL") & 1, 0)
            write("STREAM_IN", value)
        check(read("STATUS"), 1)
        check(read("LEVEL"), 0x400)
        for j, value in enumerate(batch):
            check(read("LEVEL"), (4 - j) << 8)
            check(read("STREAM_OUT"), (value + 1) & 0xffffffff)
            check(read("LEVEL"), (3 - j) << 8)
    check(read("STATUS"), 1)


if __name__ == "__main__":
    replay((HERE / "main.c").read_text(encoding="utf8"))
    print("PASS WB model: 8 registers, DMEM/IMEM load, 64 ordered replies")
