"""Build one self-contained ADR-0037 job from the frozen SIM workspace."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "g10/board")]
import numpy as np
import fv2_host_g10b as host
from g10b.common import ROOT, V2, REG, ORDER, git, order, read, sha
from g10b.session import exact
from make_g10_bundle import CONFIGS, build_registers, require, routed_build, run_g10

EVIDENCE = V2 / "evidence/runs/g10b_frozen_20261221T015517Z_2f2a079"
RUNS = ROOT / "frozen/runs"
MODEL = "ecg5_flat"
HOP = 32
CLASS = "BOARD_MEASURED"
BUILDS = {
    "K4_50": (50.0, "d2ac044e3fcd87552c8289a328df2a0929aa2d54bac6524cf28ce53db7e16d92",
              "4bd3ab31d53474a0f3ab45611f274b00b9e09eabeade1437fc849c086afb2ccf"),
    "K4_75": (76.92308, "c7637854ee5887e1a43d6dafcbabd6dcff1b5d9d77621628370f24f5c45949bf",
              "c3b4206e5c43b5faf366aae66001de7398297c6b532d413b645aa9bd959d3024"),
}
# imem, dmem and scratch in the saved hop-32 work directories (identical over 30 units).
IMAGES = {
    "B10": ("00751012b9ae9ffe671398ddc80eda0d2ef6d90ecdb17a72238209e6bfbe184f",
            "c7838fd0f7708a765b287e5c4c837d7d136c887edeb28bfab0792a4480aad90d",
            "265550c5b81ab8ca12589fa83c0a02102506d5922f4455738c5644fa77b3cda2"),
    "B7": ("d341d9f83eb4929331713f877f03e94d244efc19fbd79f9703c592fb82b838e2",
           "d566d2c7e816343ff00e46935c8b2d9d24a1730cdab54f15f08c4217a0601b21",
           "abff4b048c53a8714260f7c62629f5528e8f558d63ea492a113bdd70ee6f275c"),
    "B6": ("f8137e916956c2ab805dd8c3c1d87dec3558032a9a50c9d11961d2244312d2e1",
           "c7838fd0f7708a765b287e5c4c837d7d136c887edeb28bfab0792a4480aad90d",
           "265550c5b81ab8ca12589fa83c0a02102506d5922f4455738c5644fa77b3cda2"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, expected):
    require(digest(path.read_bytes().replace(b"\r\n", b"\n")) == expected, f"changed {path}")
    return path


def roster(mode):
    split, n, lock = {
        "paired": ("test", 30, "cc4aee26fbefac54d7e12b3fc657cce729142760482f2131945e66ee55d4c050"),
        "scale": ("board", 2198, "87483f6a2060e62a8ced69d2cb25c2227d3a92d5d19c6b23240deab8a5c1171c"),
    }[mode]
    path = pinned(EVIDENCE / f"{split}_streams_manifest.json", lock)
    manifest = read(path)
    units = manifest["units"]
    require(len(units) == n and units == sorted(set(units), key=int), "bad record order")
    return ROOT / split, manifest, sha(path)


def sim_record(cfg, unit, stream_hash):
    index = pinned(EVIDENCE / "raw_cells.sha256",
                   "6a4da97c89508870855fa38d963f0be20f7ed0f02c886dc95a2a5658402b1565")
    hashes = {name.lstrip("*"): h for h, name in map(str.split, index.read_text().splitlines())}
    path = RUNS / f"{cfg}_{MODEL}_{HOP}_{unit}.json"
    require(sha(path) == hashes[path.name], f"changed SIM record {path}")
    sim = read(path)
    require(exact(sim, (cfg, MODEL, HOP, unit), 5000 // HOP) and sim["stream_sha256"] == stream_hash,
            f"wrong SIM record {path}")
    return sim


def inputs(mode, cfg, batch, batch_size):
    root, manifest, mh = roster(mode)
    units = manifest["units"]
    require(cfg in CONFIGS, "unknown configuration")
    if mode == "scale":
        require(cfg == "B10" and type(batch) is int and type(batch_size) is int and
                batch_size > 0 and 0 <= batch * batch_size < len(units), "invalid scale batch")
        units = units[batch * batch_size:(batch + 1) * batch_size]
    else:
        require(batch is None and batch_size is None, "batch options only apply to scale")
    samples, hashes = {}, {}
    for unit in units:
        name = f"{MODEL}/{unit}.npy"
        path = root / name
        hashes[unit] = sha(path)
        require(hashes[unit] == manifest["files"][name], f"changed stream {unit}")
        x = np.load(path, allow_pickle=False)
        require(x.shape == (5000,) and x.dtype.kind == "i" and -128 <= x.min() and x.max() <= 127,
                f"invalid ECG {unit}")
        samples[unit] = x.astype(np.int64)
    return samples, hashes, mh, manifest["models"][MODEL]


def describe(mode, cfg, build, batch, batch_size, source_commit):
    reg = read(pinned(REG, "05cee94bd4bed97b6ce2b6c3fb4c0257879907297ef5af06bccbb5ef53dab91f"))
    require(reg["frozen"] is True and read(ORDER) == order(reg), "wrong stage-2 registration")
    model_path = V2 / reg["models"][MODEL]
    model = read(model_path)
    samples, hashes, mh, model_hash = inputs(mode, cfg, batch, batch_size)
    require(sha(model_path) == model_hash == reg["locks"]["models"][MODEL], "wrong ECG model")
    flags, params, sensor = run_g10.config(cfg, model)
    require(build in BUILDS, "unsupported route")
    route, result = routed_build(build, params)
    require(build_registers(result, params)[0] == 4 and
            (result["actual_mhz"], result["bit_sha256"], result["hwh_sha256"]) == BUILDS[build],
            "unexpected K4 build")
    stream = bytearray()
    segments = []
    for unit, x in samples.items():
        nh = len(x) // HOP
        words = np.asarray(run_g10.sensor_words(x, HOP, nh, sensor), dtype="<u4")
        segments.append([unit, len(stream) // 4, len(words), nh])
        stream.extend(words.tobytes())
    payload = {"fv2." + ext: (route / f"{build}.{ext}").read_bytes() for ext in ("bit", "hwh")}
    payload["stream.bin"] = stream
    payload["fv2_host_g10b.py"] = (HERE / "fv2_host_g10b.py").read_bytes()
    file_hashes = {name: digest(data) for name, data in payload.items()}
    file_hashes.update(zip(host.IMAGES, IMAGES[cfg]))
    job = dict(evidence_class=CLASS, source_commit=source_commit, mode=mode, cfg=cfg, build=build,
               batch=batch, batch_size=batch_size, model=MODEL, model_sha256=model_hash,
               registry_sha256=sha(REG), streams_manifest_sha256=mh, streams_sha256=hashes,
               fw_flags=flags, rtl_params=params, hop=HOP, K=5, fw=11, segments=segments,
               terminal_f3=cfg == "B6", sha256=file_hashes)
    return job, payload, samples, model, result


def make_bundle(dest, mode, cfg, build="K4_50", batch=None, batch_size=None):
    job, payload, *_ = describe(mode, cfg, build, batch, batch_size, git("rev-parse", "HEAD"))
    _, manifest, _ = roster("paired")
    unit = manifest["units"][0]
    work = Path(sim_record(cfg, unit, manifest["files"][f"{MODEL}/{unit}.npy"])["work"])
    for name in host.IMAGES:
        path = work / ("compiled/scratch.hex" if name == "scratch.hex" else name)
        payload[name] = path.read_bytes()
        require(digest(payload[name]) == job["sha256"][name], f"wrong frozen {name}")
    payload["job.json"] = (json.dumps(job, indent=1) + "\n").encode()
    sums = {**job["sha256"], "job.json": digest(payload["job.json"])}
    payload["SHA256SUMS"] = host.checksums(sums).encode()
    dest.parent.mkdir(parents=True, exist_ok=True)
    require(not dest.exists(), "use a fresh destination")
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        for name, data in payload.items():
            (stage / name).write_bytes(data)
        stage.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("paired", "scale"))
    parser.add_argument("cfg", choices=CONFIGS)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--build", choices=BUILDS, default="K4_50")
    parser.add_argument("--batch", type=int)
    parser.add_argument("--batch-size", type=int)
    args = parser.parse_args()
    if args.mode == "scale" and args.batch_size is None:
        args.batch_size = 200
    make_bundle(**vars(args))
