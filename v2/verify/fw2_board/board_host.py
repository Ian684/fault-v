#!/usr/bin/env python3
"""Board side of the fw2 board run (PYNQ-Z2, root, Python 3.6): runs every job of a session and writes raw receipts. check.py judges them on the PC.

  python3 board_host.py <session folder> <output folder> [--lib=rehearsal.so]

session.json holds the target, the SHA-256 of every file and the jobs. Each job starts from a reset: boot images, periodic stream, all result words.
A job that ends badly is recorded and the next one runs, because the controls are made to fail. With --lib the RTL in Verilator takes the place of the
PL (rehearse.sh): no overlay, evidence class SIM.
"""
import ctypes as C
import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import time

CTRL, STAT, IN_DATA, IN_LEVEL, OUT_LEVEL, CYC_LO, CYC_HI = 0x00, 0x04, 0x10, 0x14, 0x20, 0x24, 0x28
OUT_CRC, OUT_COUNT, IN_CONSUMED, PSTAT, ID, CAND, PARAMS, BUSY, IN_PUSHED = 0x2C, 0x30, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48, 0x4C
U32, U64 = C.c_uint32, C.c_uint64


class Job(C.Structure):
    _fields_ = [(n, U64) for n in ("period", "hop_words", "hops", "frame", "block")] + [("max_s", C.c_double)]


class Result(C.Structure):
    _fields_ = [(n, U64) for n in ("sent", "got", "raw", "blocks")] + [(n, U32) for n in ("crc", "status", "stop", "min_hop", "max_hop")] + \
               [("wall", C.c_double)]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def words(path):
    b = open(path, "rb").read()
    return (U32 * (len(b) // 4)).from_buffer_copy(b)


def main():
    src, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    rehearsal = sys.argv[3].split("=", 1)[1] if len(sys.argv) > 3 else None
    ses = json.load(open(os.path.join(src, "session.json")))
    os.makedirs(out)                                            # a new folder per run: receipts are never overwritten
    log = open(os.path.join(out, "receipts.jsonl"), "w", buffering=1)

    def emit(**o):
        log.write(json.dumps(o) + "\n")

    path = lambda n: os.path.join(src, n)  # noqa: E731
    got = {n: sha256(path(n)) for n in ses["sha256"]}
    if got != ses["sha256"]:
        emit(t="end", ok=False, error="files differ from session.json: %s" % [n for n in got if got[n] != ses["sha256"][n]])
        return 1
    lib, gcc = rehearsal, None
    if not rehearsal:
        lib = os.path.join(out, "stream_host.so")
        subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-o", lib, path("stream_host.c")])
        gcc = subprocess.check_output(["gcc", "--version"]).decode().splitlines()[0]
        from pynq import Overlay
        t0 = time.time()
        Overlay(path(ses["bit"]))                               # programs the PL (the .hwh is next to the .bit)
        overlay_s = round(time.time() - t0, 3)
        from pynq.ps import Clocks
        clock = float(Clocks.fclk0_mhz)
    lib = C.CDLL(os.path.abspath(lib))
    lib.rd.restype = U32
    lib.rd.argtypes = [U32]
    lib.wr.argtypes = [U32, U32]
    lib.wr.restype = None
    lib.boot.argtypes = [U32, C.POINTER(U32), U32]
    lib.stream_run.restype = None
    rd, wr = lib.rd, lib.wr
    if lib.map_regs():
        emit(t="end", ok=False, error="no access to the registers")
        return 1
    regs = dict(ID=rd(ID), CAND_ID=rd(CAND), PARAMS=rd(PARAMS))
    emit(t="begin", session=ses["name"], target=ses["target"], session_sha256=sha256(path("session.json")), host_sha256=sha256(os.path.abspath(__file__)),
         rehearsal=bool(rehearsal), overlay_s=None if rehearsal else overlay_s, fclk0_mhz=None if rehearsal else clock, regs=regs, sha256=got,
         host=socket.gethostname(), system=" ".join(platform.uname()), python=platform.python_version(), gcc=gcc, time=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    if regs != ses["registers"]:
        emit(t="end", ok=False, error="registers of another design")
        return 1
    wr(CTRL, 2)
    wr(CTRL, 0)
    wr(IN_DATA, 0)                                              # one store has to be exactly one push (G08 section 6)
    push = dict(pushed=rd(IN_PUSHED), level=rd(IN_LEVEL))
    wr(CTRL, 2)
    emit(t="mmio_check", ok=push == dict(pushed=1, level=1), **push)
    if push != dict(pushed=1, level=1):
        emit(t="end", ok=False, error="MMIO self-check failed")
        return 1
    start = time.time()
    for j in ses["jobs"]:
        t0 = time.time()
        wr(CTRL, 2)                                             # reset, and clear FIFOs, receipts and sticky errors
        boot = [lib.boot(base, words(path(n)), os.path.getsize(path(n)) // 4) for base, n in
                ((0, j["imem"]), (0x10000000, j["dmem"]), (0x10010000, j["scratch"]))]
        booted = boot == [0, 0, 0] and not rd(STAT) & 0x282
        boot_s = time.time() - t0
        x = words(path(j["stream"]))
        job = Job(len(x), j["hop"] // 4, j["hops"], j["K"] + 2, j["block"], j["max_s"])
        keep = [h for r in j["keep"] for h in r]
        raw, blocks = (U32 * (2 * job.frame * sum(b - a for a, b in j["keep"])))(), (U32 * (2 * (j["hops"] // j["block"]) + 2))()
        r = Result()
        if booted:
            wr(CTRL, 1)
            lib.stream_run(C.byref(job), x, blocks, (U64 * len(keep))(*keep), len(j["keep"]), raw, C.byref(r))
            time.sleep(0.02)                                    # a word too many would show in the counters read below
        lo = rd(CYC_LO)
        rec = dict(t="job", name=j["name"], booted=booted, boot_s=round(boot_s, 3), sent=r.sent, got=r.got, stop=r.stop, host_crc=r.crc,
                   min_hop=r.min_hop, max_hop=r.max_hop, wall_s=round(r.wall, 3), hw_crc=rd(OUT_CRC), hw_count=rd(OUT_COUNT), hw_consumed=rd(IN_CONSUMED),
                   hw_pushed=rd(IN_PUSHED), hw_cycles=rd(CYC_HI) << 32 | lo, hw_busy=rd(BUSY), out_level=rd(OUT_LEVEL), status_at_end=r.status,
                   status=rd(STAT), program_status=rd(PSTAT), files={})
        for kind, buf, n in (("raw", raw, r.raw), ("blocks", blocks, r.blocks)):
            name = "%s.%s.bin" % (j["name"], kind)
            with open(os.path.join(out, name), "wb") as f:
                f.write(bytes(buf)[:8 * n])
            rec["files"][name] = sha256(os.path.join(out, name))
        emit(**rec)
        print(j["name"], "stop", r.stop, "words", r.got, "%.1f s" % r.wall, flush=True)
    wr(CTRL, 0)                                                 # leave the SoC in reset
    emit(t="end", ok=True, wall_s=round(time.time() - start, 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
