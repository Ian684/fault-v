"""Offline tests. No board, relay or toolchain invocation."""
import ast
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import struct
import unittest
import zlib
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import make_g10b_bundle as m
from make_g10b_bundle import host
from verify_g10b_receipts import summarize, verify
from test_g10_board import FakeMMIO


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / "bundle"
        self.receipt = self.bundle / "receipts.jsonl"

    def run_host(self, frames, build):
        _, route = m.routed_build(build, m.run_g10.K4)
        cand, params = m.build_registers(route, m.run_g10.K4)
        regs = {host.ID: host.PL_ID, host.CAND: cand, host.PARAMS: params}
        traces = iter(frames)

        class Board(FakeMMIO):
            # Eager like the PL: a hop is computed as soon as its input words are in the FIFO, whether or not the host
            # drains. More than OUT_DEPTH queued output words sets the sticky out_overflow bit 6 (STAT 0x40) and the
            # extra words are lost, as in fv2_board_impl.sv.
            overflow = False

            def __setitem__(self, index, value):
                if index * 4 == host.CTRL and value == 1:
                    self.replay = next(traces)
                if index * 4 == host.CTRL and value & 2:
                    self.overflow = False
                super().__setitem__(index, value)
                while (index * 4 == host.IN_DATA and self.run and self.h < len(self.replay)
                       and len(self.inq) >= self.checkpoint):
                    for _ in range(self.checkpoint):
                        self.inq.popleft()
                        self.consumed += 1
                    frame_words = list(self.replay[self.h])
                    if self.terminal is not None and self.h == len(self.replay) - 1:
                        frame_words.append(self.terminal)
                    for ts, word in frame_words:
                        if len(self.outq) >= 256:  # hardware depth, independent of the host constant
                            self.overflow = True
                            continue
                        self.outq.append((ts, word))
                        self.crc = zlib.crc32(struct.pack("<I", word), self.crc)
                        self.count += 1
                    self.h += 1

            def __getitem__(self, index):
                value = super().__getitem__(index)
                if index * 4 == host.STAT and self.overflow:
                    value |= 0x40
                return value

        board = Board(frames[0], 8, regs)
        modules = {"pynq": SimpleNamespace(Overlay=lambda path: None),
                   "pynq.ps": SimpleNamespace(Clocks=SimpleNamespace(fclk0_mhz=route["actual_mhz"]))}
        with patch.dict(sys.modules, modules), patch.object(host, "ARRAY_FACTORY", lambda: board):
            self.assertEqual(host.run(self.bundle / "job.json", self.receipt), 0)
        self.assertIsNone(next(traces, None))

    def test_out_fifo_pacing(self):
        # The first board run overflowed the output FIFO at hop 32; the eager fake must catch the unpaced feed.
        root, manifest, mh = m.roster("paired")
        unit = manifest["units"][0]
        sim = m.sim_record("B10", unit, manifest["files"][f"{m.MODEL}/{unit}.npy"])
        raw = (Path(sim["work"]) / "soc.log").read_text(encoding="utf8")
        words = [(int(c), int(w, 16)) for c, w in re.findall(r"^OUT (\d+) ([0-9a-fA-F]+)", raw, re.M)]
        frames = [[words[i:i+11] for i in range(0, len(words), 11)]]
        with patch.object(m, "roster", return_value=(root, dict(manifest, units=[unit]), mh)):
            m.make_bundle(self.bundle, "paired", "B10")
            self.run_host(frames, "K4_50")
            self.assertEqual(verify(self.bundle)["sim_l2"], dict(equal=156, differing=0))
            rows = [json.loads(line) for line in self.receipt.read_text().splitlines()]
            self.assertLessEqual(max(r.get("max_out_level", 0) for r in rows), host.OUT_DEPTH)
            self.receipt.unlink()
            with patch.object(host, "OUT_DEPTH", 10 ** 6):  # unpaced feed, as in the first board run
                with self.assertRaises(AssertionError):
                    self.run_host(frames, "K4_50")
            rows = [json.loads(line) for line in self.receipt.read_text().splitlines()]
            self.assertIn("error status", rows[-2].get("error") or "")

    def test_python36(self):
        ast.parse(Path(host.__file__).read_text(encoding="utf8"), feature_version=(3, 6))

    def test_frozen_paired(self):
        root, manifest, mh = m.roster("paired")
        unit = manifest["units"][0]
        sim = m.sim_record("B10", unit, manifest["files"][f"{m.MODEL}/{unit}.npy"])
        raw = (Path(sim["work"]) / "soc.log").read_text(encoding="utf8")
        words = [(int(c), int(w, 16)) for c, w in re.findall(r"^OUT (\d+) ([0-9a-fA-F]+)", raw, re.M)]
        self.assertEqual(len(words), 156 * 11)
        with patch.object(m, "roster", return_value=(root, dict(manifest, units=[unit]), mh)):
            m.make_bundle(self.bundle, "paired", "B10")
            self.run_host([[words[i:i+11] for i in range(0, len(words), 11)]], "K4_50")
            result = verify(self.bundle)
            self.assertEqual(result["sim_l2"], dict(equal=156, differing=0))
            rows = [json.loads(line) for line in self.receipt.read_text().splitlines()]
            rows[2]["words"][2] ^= 1
            self.receipt.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with self.assertRaisesRegex(ValueError, "logit mismatch"):
                verify(self.bundle)
        with self.assertRaisesRegex(ValueError, "job differs"):
            verify(self.bundle)

    def test_scale_batch(self):
        real_roster = m.roster
        model = m.V2 / m.read(m.REG)["models"][m.MODEL]
        oracle = m.run_g10.Oracle(m.read(model))
        units = ["11", "22"]
        manifest = dict(units=units, models={m.MODEL: m.sha(model)}, files={})
        (self.root / m.MODEL).mkdir()
        traces = []
        rng = np.random.default_rng(37)
        for unit in units:
            x = rng.integers(-128, 128, 5000)
            name = f"{m.MODEL}/{unit}.npy"
            np.save(self.root / name, x)
            manifest["files"][name] = m.sha(self.root / name)
            frames = []
            for h in range(156):
                end = (h + 1) * 32
                ref = oracle.window(x[:end], end - 1)
                words = [0xf3000000 | h, 0xf2000000 | h, *ref["logits"], ref["cls"], 0xf4000000 | h, 0, 0]
                frames.append([(100*h+i+1, int(w) & 0xffffffff) for i, w in enumerate(words)])
            traces.append(frames)

        def roster(mode):
            if mode == "paired":
                return real_roster(mode)
            return self.root, manifest, m.digest(json.dumps(manifest).encode())

        with patch.object(m, "roster", roster):
            m.make_bundle(self.bundle, "scale", "B10", "K4_75", 0, 2)
            self.run_host(traces, "K4_75")
            result = summarize("scale", [self.bundle])
            self.assertEqual((result["record_count"], result["hops"], result["distinct_windows"]), (2, 312, 250))
            self.assertNotIn("sim_l2", result["runs"][0])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                summarize("scale", [self.bundle, self.bundle])
            rows = self.receipt.read_text().splitlines()
            row = json.loads(rows[-3])
            row["words"][7] ^= 1
            rows[-3] = json.dumps(row)
            self.receipt.write_text("\n".join(rows))
            with self.assertRaisesRegex(ValueError, "class mismatch"):
                verify(self.bundle)


if __name__ == "__main__":
    unittest.main()
