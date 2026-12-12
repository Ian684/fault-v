"""Replay a frozen B10 SIM log through the board host with fake scalar MMIO."""
from collections import deque
import json
from pathlib import Path
import re
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import patch
import zlib

sys.dont_write_bytecode = True
import numpy as np

import fv2_host_g10 as host
import make_g10_bundle as maker
from make_g10_bundle import (HERE, REGISTRY, V2, build_registers, load_json, primary, routed_build, run_g10,
                             unit_input)
from verify_g10_receipts import frame, pair, verify, verify_segment

FROZEN = V2 / "evidence/runs/g10_frozen_20261210T085408Z_e2cd0de"


class FakeMMIO:
    def __init__(self, replay, checkpoint, regs, terminal=None):
        self.array = self
        self.replay, self.checkpoint, self.regs = replay, checkpoint, regs
        self.terminal = terminal
        self.stores, self.boot_writes, self.run = 0, 0, False
        self.clear()

    def clear(self):
        self.inq, self.outq = deque(), deque()
        self.crc = self.count = self.consumed = self.pushed = self.h = 0
        self.read_stamp = False

    def __setitem__(self, index, value):
        if type(index) is not int or type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
            raise AssertionError("MMIO write must be one scalar uint32 store")
        self.stores += 1
        addr = 4 * index
        if addr == host.CTRL:
            self.run = bool(value & 1)
            if value & 2:
                self.clear()
        elif addr == host.IN_DATA:
            assert len(self.inq) < host.IN_DEPTH, "input overflow"
            self.inq.append(value)
            self.pushed += 1
        elif addr == host.BOOT_DATA:
            assert not self.run, "boot write while running"
            self.boot_writes += 1
        else:
            assert addr == host.BOOT_ADDR, f"unexpected store {addr}"

    def __getitem__(self, index):
        addr = index * 4
        if addr == host.OUT_LEVEL and self.run and len(self.inq) >= self.checkpoint and not self.outq:
            for _ in range(self.checkpoint):
                self.inq.popleft()
                self.consumed += 1
            frame_words = list(self.replay[self.h])
            if self.terminal is not None and self.h == len(self.replay) - 1:
                frame_words.append(self.terminal)
            for ts, word in frame_words:
                self.outq.append((ts, word))
                self.crc = zlib.crc32(struct.pack("<I", word), self.crc)
                self.count += 1
            self.h += 1
        if addr == host.OUT_TS:
            assert not self.read_stamp
            self.read_stamp = True
            return self.outq[0][0]
        if addr == host.OUT_DATA:
            assert self.read_stamp, "OUT_DATA must be preceded by OUT_TS"
            self.read_stamp = False
            return self.outq.popleft()[1]
        return {host.IN_LEVEL: len(self.inq), host.OUT_LEVEL: len(self.outq), host.OUT_CRC: self.crc,
                host.OUT_COUNT: self.count, host.IN_CONSUMED: self.consumed, host.IN_PUSHED: self.pushed,
                host.CYC_LO: self.replay[-1][-1][0] + 10000, host.CYC_HI: 0, host.BUSY: 0,
                host.PSTAT: 0, host.STAT: int(self.run) << 8, **self.regs}[addr]


class BoardReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory(prefix=".g10_test_", dir=HERE)
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        mirror = patch("verify_g10_receipts.HERE", cls.root)
        mirror.start()
        cls.addClassCleanup(mirror.stop)
        cls.bundle = root = cls.root / "bundle"
        root.mkdir()
        reg = load_json(REGISTRY)
        key, hop, units, mpath = primary(reg)
        unit = units[2]  # A full frozen unit with 64 hops.
        model = load_json(mpath)
        K = len(model["fc2"]["bias"])
        _, x, nh = unit_input(reg, key, unit, hop, model, root)
        cls.model, cls.x = model, x
        flags, params, mode = run_g10.config("B10", model)
        data = np.asarray(run_g10.sensor_words(x, hop, nh, mode), dtype="<u4")
        (root / "stream.bin").write_bytes(data.tobytes())
        cls.job = job = dict(hop=hop, K=K, fw=K + 6, segments=[[unit, 0, len(data), nh]])
        (root / "job.json").write_text(json.dumps(job), encoding="utf-8")
        cls.sim = load_json(FROZEN / "runs" / f"B10_{key}_{hop}_{unit}.json")
        work = Path(cls.sim["work"])
        if not work.is_dir():
            work = V2 / "verify/soc" / work.name
        # Missing raw output is an error. Synthesizing logits with the oracle would
        # make the verifier compare the oracle's output against itself.
        raw = (work / "soc.log").read_text(encoding="utf-8")
        out = [(int(c), int(w, 16)) for c, w in re.findall(r"^OUT (\d+) ([0-9a-f]+)", raw, re.M)]
        if len(out) != nh * job["fw"]:
            raise ValueError("raw SIM output count differs from the frozen record")
        cls.replay = [out[i:i + job["fw"]] for i in range(0, len(out), job["fw"])]
        for name, source in zip(host.IMAGES, ("imem.hex", "dmem.hex", "compiled/scratch.hex")):
            shutil.copyfile(work / source, root / name)
        routed, build = routed_build("K4_50", params)
        for ext in ("bit", "hwh"):
            shutil.copyfile(routed / f"K4_50.{ext}", root / f"fv2.{ext}")
        shutil.copyfile(HERE / "fv2_host_g10.py", root / "fv2_host_g10.py")
        cls.manifest = dict(tag="B10_K4_50_replay", cfg="B10", build="K4_50", build_result=build, model=key,
                            model_sha256=host.sha256(mpath), registry_sha256=host.sha256(REGISTRY),
                            fw_flags=flags, rtl_params=params, sha256={n: host.sha256(root / n) for n in host.FILES})
        (root / "manifest.json").write_text(json.dumps(cls.manifest), encoding="utf-8")
        cand, packed = build_registers(build, params)
        cls.mmio = FakeMMIO(cls.replay, hop // 4, {host.ID: host.PL_ID, host.CAND: cand, host.PARAMS: packed})
        pynq = types.SimpleNamespace(Overlay=lambda _: None, MMIO=lambda *_: cls.mmio)
        ps = types.SimpleNamespace(Clocks=types.SimpleNamespace(fclk0_mhz=50.0))
        cls.receipts = cls.root / "faithful.jsonl"
        with patch.dict(sys.modules, {"pynq": pynq, "pynq.ps": ps}), patch.object(host, "ARRAY_FACTORY", lambda: cls.mmio):
            if host.run(root / "job.json", cls.receipts):
                raise ValueError(cls.receipts.read_text(encoding="utf-8"))

    def mutated(self, change):
        rows = [json.loads(line) for line in self.receipts.read_text(encoding="utf-8").splitlines()]
        change(rows)
        path = self.root / f"{self._testMethodName}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return verify(self.bundle, path, FROZEN)

    def assert_rejected(self, result, reason):
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(any(reason in error for error in result["errors"]), result["errors"])

    def test_faithful_sim_replay(self):
        result = verify(self.bundle, self.receipts, FROZEN)
        self.assertEqual(result["verdict"], "PASS", result["errors"])
        self.assertEqual(result["records"][0]["l2"], self.sim["l2"])
        self.assertEqual(result["records"][0]["l3"], self.sim["l3"])
        self.assertEqual(result["sim_l2"], dict(equal=len(self.replay), differing=0))

    def test_scalar_mmio(self):
        writes = sum(len((self.bundle / name).read_text().splitlines()) for name in host.IMAGES)
        self.assertEqual(self.mmio.boot_writes, writes)
        self.assertEqual(self.mmio.stores, 2 * writes + self.job["segments"][0][2] + 7)

    def test_changed_logit(self):
        self.assert_rejected(self.mutated(lambda rows: rows[2]["words"].__setitem__(2, 0)), "logit mismatch")

    def test_changed_class(self):
        i = self.job["K"] + 2
        def change(rows):
            words = rows[2]["words"]
            words[i] = (words[i] + 1) % self.job["K"]
        self.assert_rejected(self.mutated(change), "class mismatch")

    def test_wrong_hw_crc(self):
        self.assert_rejected(self.mutated(lambda rows: rows[-2].update(hw_crc="00000000")), "CRC mismatch")

    def test_dropped_hop(self):
        self.assert_rejected(self.mutated(lambda rows: rows.pop(2)), f"of {len(self.replay)} hops")

    def test_shifted_timestamp(self):
        i = self.job["K"] + 2
        def shift(rows):
            rows[2]["ts"][i] += 1
        result = self.mutated(shift)
        self.assertEqual(result["verdict"], "PASS", result["errors"])
        self.assertEqual(result["sim_l2"], dict(equal=len(self.replay) - 1, differing=1))
        self.assertEqual(result["records"][0]["sim_l2"]["differing_hops"], [0])

    def test_wrong_manifest_bit_identity(self):
        d = self.root / "wrong_bit"
        shutil.copytree(self.bundle, d)
        man = load_json(d / "manifest.json")
        man["sha256"]["fv2.bit"] = "0" * 64
        (d / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
        self.assert_rejected(verify(d, self.receipts), "file identity mismatch: fv2.bit")

    def test_timestamp_wrap(self):
        ts, words = map(list, zip(*self.replay[0]))
        shifted = [(t - ts[0] - 1) & 0xFFFFFFFF for t in ts]
        self.assertEqual(frame(0, dict(words=words, ts=shifted), self.job["K"], None)[2], self.sim["l2"][0])

    def test_b6_terminal_stamp(self):
        hop, K = self.job["hop"], self.job["K"]
        terminal = (self.replay[0][-1][0] + 100, 0xF3000001)
        fake = FakeMMIO(self.replay[:1], hop // 4, {}, terminal)
        segment = ["fixture", 0, hop // 4, 1]
        rows = []
        stream = (self.bundle / "stream.bin").read_bytes()[:hop]
        with patch.object(host, "ARRAY_FACTORY", lambda: fake):
            self.assertTrue(host.run_segment(host.PL(), rows.append, 0, segment, stream, [[], [], []],
                                             K + 6, terminal_f3=True))
        self.assertEqual([r["t"] for r in rows], ["hop", "seg_end"])
        self.assertEqual(rows[-1]["hw_count"], K + 7)
        self.assertEqual(rows[-1]["terminal"], dict(ts=terminal[0], word=terminal[1]))
        record = dict(config="B6", hop=hop, l2=[], l3=[], l0=[], jobs=[])
        verify_segment(0, segment, rows[:1], rows[-1], record, K, self.x, run_g10.Oracle(self.model))
        rows[-1]["terminal"]["word"] ^= 1
        with self.assertRaisesRegex(ValueError, "invalid B6 terminal stamp"):
            verify_segment(0, segment, rows[:1], rows[-1], record, K, self.x, run_g10.Oracle(self.model))

    def test_pair_bootstrap(self):
        def run(cfg, rate):
            r = {k: self.sim[k] for k in ("model", "hop", "unit")}
            r.update(config=cfg, status="OK", exact=True, l2_host_limited=False, l2=[rate] * 10)
            return dict(config=cfg, verdict="PASS", evidence_class="BOARD_MEASURED", records=[r],
                        fclk0_mhz=50, manifest=self.manifest)
        result = pair(run("B7", 22), run("B10", 20))
        self.assertEqual((result["n_ok"], result["n_units"], result["median"], result["ci95"]),
                         (1, 30, 1.1, [1.1, 1.1]))
        with self.assertRaisesRegex(ValueError, "expects B7"):
            pair(run("B6", 22), run("B10", 20))

    def test_bundle_image_fallback(self):
        board = self.root / "builder"
        board.mkdir()
        shutil.copyfile(HERE / "fv2_host_g10.py", board / "fv2_host_g10.py")
        images = [b"00000000\n"] * 3
        # Simulate a compiler that depends on the unit so the builder must keep
        # the first pair of images and prepare the remaining unit separately.
        def prepare(_scratch, _cfg, _model, _hop, unit, *_args):
            return self.job["K"], [f"{int(unit[-2:]):08x}\n".encode()] + images[1:]
        with patch.object(maker, "HERE", board), patch.object(maker, "OUT", board / "out"), \
                patch.object(maker, "prepare", side_effect=prepare) as mocked:
            bundle = maker.make_bundle("B7", 3, "K4_50")
        self.assertEqual(mocked.call_count, 3)
        job = load_json(bundle / "job.json")
        self.assertEqual([s[0] for s in job["segments"]], [f"speech_test_{i:02d}" for i in range(3)])
        for si, names in enumerate(job["segment_images"]):
            self.assertEqual((bundle / names[0]).read_text().strip(), f"{si:08x}")
        manifest = load_json(bundle / "manifest.json")
        self.assertEqual(manifest, load_json(board / "bundles/B7_K4_50_primary.json"))
        self.assertFalse(manifest["images_identical"])
        self.assertEqual(manifest["sha256"], {name: host.sha256(bundle / name) for name in manifest["sha256"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
