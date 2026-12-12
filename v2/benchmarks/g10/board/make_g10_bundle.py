"""Package a G10 primary-cell board job using the SIM image and stream builders."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import numpy as np

from fv2_host_g10 import FILES, IMAGES, sha256

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[2]
REPO = V2.parent
OUT = REPO.parent / "data/derived/board/bundles_g10"
REGISTRY = HERE.parent / "registry.json"
sys.path.insert(0, str(HERE.parent))
import run_frozen
import run_g10

CONFIGS = ("B10", "B7", "B6")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def primary(reg):
    key, hop = reg["primary"]["model"], reg["primary"]["hop"]
    require(reg["frozen"] is True and (key, hop) == ("kws10_primary_flat", 256), "wrong frozen primary cell")
    units = next(w["units"] for w in reg["workloads"] if w["model"] == key)
    require(units == ["speech_test_%02d" % i for i in range(30)], "wrong frozen unit roster")
    return key, hop, units, V2 / reg["models"][key]


def unit_input(reg, key, unit, hop, model, scratch):
    """Reuse the frozen runner's cache read-only. Create any missing stream in scratch."""
    saved = run_frozen.CACHE
    cache_file = Path(saved) / ("%s_%.12g.npy" % (unit, model["input_scale"]))
    if not cache_file.is_file():
        run_frozen.CACHE = str(scratch)
    try:
        path = run_frozen.unit_stream(reg, key, unit)
    finally:
        run_frozen.CACHE = saved
    x = np.load(path).astype(np.int64)
    nh = len(x) // hop
    require(nh > 0, f"no full hops in {unit}")
    return path, x, nh


def build_registers(build, params):
    require(build["pass"] is True, "routed build did not pass")
    generics = {}
    for entry in build["generics"]:
        k, v = entry.split(":")
        require(k not in generics, f"duplicate build generic {k}")
        generics[k] = int(v)
    cand = generics.pop("CAND_ID", 0)
    require(generics == params, f"build generics {generics} differ from SIM parameters {params}")
    # fv2_board_impl PARAMS: matching explicit generics and the routed wrapper's defaults.
    packed = (params["CPU_REQ_DEC"] << 31 | 16 << 24 | 8 << 16 | 1 << 13 |
              params["CPU_REQ_REG"] << 12 | 9 << 5 | 8)
    return cand, packed


def routed_build(tag, params):
    require(re.fullmatch(r"[A-Za-z0-9_]+", tag), "invalid build tag")
    relative = Path("v2/fpga/g8_board/out") / tag
    path = REPO / relative
    if not path.exists():
        # Routed products are ignored by Git and may only exist in the main checkout.
        common = subprocess.check_output(["git", "rev-parse", "--git-common-dir"], cwd=REPO, text=True).strip()
        path = (REPO / common).resolve().parent / relative
    build = load_json(path / "build.json")
    require(build["tag"] == tag, "build tag mismatch")
    build_registers(build, params)
    for ext in ("bit", "hwh"):
        require(sha256(path / f"{tag}.{ext}") == build[f"{ext}_sha256"], f"routed {ext} hash mismatch")
    return path, build


def prepare(scratch, cfg, model_path, hop, unit, stream_path, nh, flags, params):
    # run_soc derives its output directory from HERE. Override that location in the
    # child only so preparation uses the original compiler and firmware paths.
    bootstrap = ("import sys, run_soc; run_soc.HERE = sys.argv[1]; "
                 "sys.argv = sys.argv[2:]; run_soc.main()")
    rp = ",".join(f"{k}:{v}" for k, v in params.items())
    cmd = [sys.executable, "-B", "-c", bootstrap, str(scratch), "run_soc.py", unit, str(model_path),
           str(hop), str(stream_path), str(nh), f"--fw-flags={flags}", f"--rtl-params={rp}", "--prepare-only=1"]
    if cfg == "B7":
        cmd.append(f"--tool={V2 / 'tools/fv2c_b7.py'}")
    result = subprocess.run(cmd, cwd=run_g10.SOC, capture_output=True, text=True,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    require(result.returncode == 0, "prepare-only failed:\n" + result.stdout + result.stderr)
    info = json.loads(result.stdout.strip().splitlines()[-1])
    work = Path(info["work"])
    return info["K"], [(work / p).read_bytes() for p in ("imem.hex", "dmem.hex", "compiled/scratch.hex")]


def make_bundle(cfg, n_units, build_tag):
    reg = load_json(REGISTRY)
    key, hop, units, model_path = primary(reg)
    model = load_json(model_path)
    flags, params, mode = run_g10.config(cfg, model)
    build_dir, build = routed_build(build_tag, params)
    tag = f"{cfg}_{build_tag}_primary"
    dest, mirror = OUT / tag, HERE / "bundles" / f"{tag}.json"
    require(not dest.exists() and not mirror.exists(), f"bundle or manifest already exists for {tag}")
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".g10_prepare_", dir=OUT) as tmp:
        scratch = Path(tmp)
        stage = scratch / tag
        stage.mkdir()
        inputs = [unit_input(reg, key, unit, hop, model, scratch) for unit in units[:max(2, n_units)]]
        prepared = [prepare(scratch, cfg, model_path, hop, unit, p, nh, flags, params)
                    for unit, (p, _, nh) in zip(units[:2], inputs)]
        K, images = prepared[0]
        require(K == len(model["fc2"]["bias"]) and prepared[1][0] == K, "compiler class count differs from model")
        segments, offset = [], 0
        with (stage / "stream.bin").open("xb") as stream:
            for unit, (path, x, nh) in zip(units[:n_units], inputs):
                words = np.asarray(run_g10.sensor_words(x, hop, nh, mode), dtype="<u4")
                stream.write(words.tobytes())
                segments.append([unit, offset, len(words), nh])
                offset += len(words)
                if prepared[0] != prepared[1] and unit not in units[:2]:
                    prepared.append(prepare(scratch, cfg, model_path, hop, unit, path, nh, flags, params))
        job = dict(hop=hop, K=K, fw=K + 6, segments=segments)
        if cfg == "B6":
            job["terminal_f3"] = True
        files = list(FILES)
        for name, data in zip(IMAGES, images):
            (stage / name).write_bytes(data)
        if prepared[0] != prepared[1]:
            job["segment_images"] = []
            for si, (seg_k, seg_images) in enumerate(prepared[:n_units]):
                require(seg_k == K, "compiler class count differs between units")
                names = [f"seg{si}_{name}" for name in IMAGES]
                for name, data in zip(names, seg_images):
                    (stage / name).write_bytes(data)
                files.extend(names)
                job["segment_images"].append(names)
        for ext in ("bit", "hwh"):
            shutil.copyfile(build_dir / f"{build_tag}.{ext}", stage / f"fv2.{ext}")
        shutil.copyfile(HERE / "fv2_host_g10.py", stage / "fv2_host_g10.py")
        (stage / "job.json").write_text(json.dumps(job, indent=1) + "\n", encoding="utf-8")
        manifest = dict(tag=tag, cfg=cfg, build=build_tag, build_result=build, model=key,
                        model_sha256=sha256(model_path), registry_sha256=sha256(REGISTRY), source_commit=source_commit,
                        fw_flags=flags, rtl_params=params, images_identical=prepared[0] == prepared[1],
                        image_check_units=units[:2], sha256={name: sha256(stage / name) for name in files})
        data = json.dumps(manifest, indent=1) + "\n"
        (stage / "manifest.json").write_text(data, encoding="utf-8")
        mirror.parent.mkdir(exist_ok=True)
        stage.rename(dest)
        with mirror.open("x", encoding="utf-8") as f:
            f.write(data)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cfg", choices=CONFIGS)
    parser.add_argument("--units", type=int, choices=range(1, 31), default=30)
    parser.add_argument("--build", default="K4_50")
    args = parser.parse_args()
    try:
        print(make_bundle(args.cfg, args.units, args.build))
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
