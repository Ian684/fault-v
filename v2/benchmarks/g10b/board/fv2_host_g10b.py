#!/usr/bin/env python3
"""Run a G10b bundle as root on the PYNQ-Z2 (PYNQ Python 3.6+)."""
import hashlib
import json
from pathlib import Path
import socket
import struct
import sys
import time
import zlib

BASE, SPAN = 0x43C00000, 0x10000
CTRL, STAT, BOOT_ADDR, BOOT_DATA, IN_DATA, IN_LEVEL = 0, 4, 8, 12, 16, 20
OUT_TS, OUT_DATA, OUT_LEVEL, CYC_LO, CYC_HI, OUT_CRC = 24, 28, 32, 36, 40, 44
OUT_COUNT, IN_CONSUMED, PSTAT, ID, CAND, PARAMS, BUSY, IN_PUSHED = 48, 52, 56, 60, 64, 68, 72, 76
PL_ID = 0xF2B00100
IN_DEPTH = 512
OUT_DEPTH = 256  # output FIFO words (fv2_board_impl OUT_AW 8)
ARRAY_FACTORY = None  # set by test_g10b_board.py; None on the board
BAD_STATUS = 0x2E1  # button reset, sticky errors, halted
FILES = ("fv2.bit", "fv2.hwh", "imem.hex", "dmem.hex", "scratch.hex",
         "stream.bin", "fv2_host_g10b.py", "job.json")
IMAGES = ("imem.hex", "dmem.hex", "scratch.hex")


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class PL:
    """Same register access as verify/board/fv2_host.py (board-proven in G8 after run 20261205T121152Z): a numpy uint32
    view of /dev/mem, one AXI access per call. struct.pack_into on the mmap is a memcpy that issued 5 AXI writes."""

    def __init__(self):
        if ARRAY_FACTORY is not None:                    # tests only: a fake register array
            self.a = ARRAY_FACTORY()
            return
        import mmap
        import os
        import numpy as np
        self.fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
        self.m = mmap.mmap(self.fd, SPAN, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=BASE)
        self.a = np.frombuffer(self.m, np.uint32)

    def rd(self, addr):
        return int(self.a[addr >> 2])

    def wr(self, addr, word):
        # G08 §6: one uint32 store. A memcpy into the mapping can issue several AXI writes.
        self.a[addr >> 2] = word & 0xFFFFFFFF


def run_segment(pl, emit, si, segment, stream, images, fw, terminal_f3=False):
    unit, offset, count, nh = segment
    start = time.monotonic()
    pl.wr(CTRL, 2)
    for base, image in zip((0, 0x10000000, 0x10010000), images):
        for i, word in enumerate(image):
            pl.wr(BOOT_ADDR, base + 4 * i)
            pl.wr(BOOT_DATA, word)
    boot_ok = not (pl.rd(STAT) & 0x282)
    boot_s = time.monotonic() - start
    words = struct.unpack_from("<%dI" % count, stream, 4 * offset)
    sent = got = crc = hi = max_out = 0
    empty = False
    stamps, frame = [], []
    terminal = None
    target = nh * fw + int(terminal_f3)
    # Pace the feed by hops in flight, not only by input FIFO space: at ECG hop 32 a full input FIFO (512 words) is 64
    # hops = 704 output words, which overflows the 256-word output FIFO (first board run 2026-12-21, STAT 0x140).
    # Hops sent but not yet drained stay <= ahead, so at most ahead * fw (+1 B6 terminal) output words are queued.
    ahead = max(1, (OUT_DEPTH - 2) // fw - 1)
    err = None if boot_ok else "boot status failed"
    if boot_ok:
        pl.wr(CTRL, 1)
    last = time.monotonic()
    while err is None and got < target:
        level = pl.rd(IN_LEVEL)
        empty |= level == 0
        stop = min(count, sent + IN_DEPTH - level, (got // fw + ahead) * count // nh)
        for word in words[sent:stop]:
            pl.wr(IN_DATA, word)
        sent = stop
        level = pl.rd(OUT_LEVEL)
        max_out = max(max_out, level)
        while level and got < target:
            stamp = pl.rd(OUT_TS)
            word = pl.rd(OUT_DATA)
            crc = zlib.crc32(struct.pack("<I", word), crc)
            got += 1
            last = time.monotonic()
            if got > nh * fw:
                # B6 starts the next hop before blocking on the empty input FIFO.
                terminal = dict(ts=stamp, word=word)
                if word != (0xF3000000 | nh):
                    err = "invalid B6 terminal stamp %08x" % word
                break
            stamps.append(stamp)
            frame.append(word)
            if len(frame) == fw:
                emit(dict(t="hop", seg=si, unit=unit, hop_index=hi, ts=stamps, words=frame,
                          max_out_level=max_out, in_level_zero=empty))
                hi += 1
                stamps, frame = [], []
                max_out, empty = 0, False
            level = pl.rd(OUT_LEVEL)
            max_out = max(max_out, level)
        status = pl.rd(STAT)
        if status & BAD_STATUS:
            err = "halted (cause %d)" % ((status >> 16) & 0xFF) if status & 1 else "error status %08x" % status
        elif time.monotonic() - last >= 5:
            err = "no output for 5 s"

    lo = pl.rd(CYC_LO)
    cycles = (pl.rd(CYC_HI) << 32) | lo
    status = pl.rd(STAT)
    if err is None and status & (BAD_STATUS | 8):
        err = "final status %08x" % status
    emit(dict(t="seg_end", seg=si, unit=unit, hops=nh, boot_ok=boot_ok, boot_s=round(boot_s, 3),
              sent_words=sent, drained_words=got, partial=frame, terminal=terminal, host_crc="%08x" % crc,
              hw_crc="%08x" % pl.rd(OUT_CRC), hw_count=pl.rd(OUT_COUNT), hw_consumed=pl.rd(IN_CONSUMED),
              hw_pushed=pl.rd(IN_PUSHED), hw_cycles=cycles, hw_seq_busy=pl.rd(BUSY), status="%08x" % status,
              program_status="%08x" % pl.rd(PSTAT), wall_s=round(time.monotonic() - start, 3), error=err))
    return err is None


def checksums(hashes):
    return "".join("%s  %s\n" % (hashes[n], n) for n in sorted(hashes))


def run(job_path, out_path):
    from pynq import Overlay

    job_path = Path(job_path).resolve()
    root = job_path.parent
    job = json.loads(job_path.read_text())
    with Path(out_path).open("x", buffering=1) as out:
        def emit(record):
            out.write(json.dumps(record) + "\n")

        pl = None
        start = time.monotonic()
        try:
            names = FILES
            hashes = {name: sha256(root / name) for name in names}
            if hashes != {**job["sha256"], "job.json": hashes["job.json"]}:
                raise ValueError("payload hash mismatch")
            if (root / "SHA256SUMS").read_text() != checksums(hashes):
                raise ValueError("SHA256SUMS mismatch")
            images = {name: [int(line, 16) for line in (root / name).read_text().splitlines() if line.strip()]
                      for name in names if name.endswith(".hex")}
            stream = (root / "stream.bin").read_bytes()
            t0 = time.monotonic()
            Overlay(str(root / "fv2.bit"))
            overlay_s = time.monotonic() - t0
            try:
                from pynq.ps import Clocks
                fclk = float(Clocks.fclk0_mhz)
            except Exception as exc:
                fclk = "unavailable: %s" % exc
            pl = PL()
            regs = dict(id=pl.rd(ID), cand=pl.rd(CAND), params=pl.rd(PARAMS))
            emit(dict(t="begin", evidence_class=job["evidence_class"],
                      time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), host=socket.gethostname(),
                      job=job, sha256=hashes, job_sha256=hashes["job.json"], overlay_s=round(overlay_s, 3),
                      fclk0_mhz=fclk, regs=regs))
            if regs["id"] != PL_ID:
                raise ValueError("wrong PL ID %08x" % regs["id"])
            pl.wr(CTRL, 2)
            pl.wr(CTRL, 0)
            pl.wr(IN_DATA, 0)
            pushed, level = pl.rd(IN_PUSHED), pl.rd(IN_LEVEL)
            pl.wr(CTRL, 2)
            ok = pushed == level == 1
            emit(dict(t="mmio_check", ok=ok, in_pushed=pushed, in_level=level))
            if not ok:
                raise ValueError("MMIO self-check failed")
            for si, segment in enumerate(job["segments"]):
                if not run_segment(pl, emit, si, segment, stream, [images[name] for name in IMAGES],
                                   job["fw"], job.get("terminal_f3", False)):
                    raise ValueError("segment %d failed" % si)
        except Exception as exc:
            emit(dict(t="end", ok=False, error=str(exc)))
            return 1
        finally:
            if pl is not None:
                pl.wr(CTRL, 0)
        emit(dict(t="end", ok=True, wall_s=round(time.monotonic() - start, 3)))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: fv2_host_g10b.py <job.json> <receipts.jsonl>")
    sys.exit(run(*sys.argv[1:]))
