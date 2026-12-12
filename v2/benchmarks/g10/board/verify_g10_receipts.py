"""Verify G10 board receipts on the PC and optionally compare to frozen SIM."""
import argparse
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import zlib

sys.dont_write_bytecode = True
import numpy as np

from fv2_host_g10 import BAD_STATUS, FILES, IMAGES, PL_ID, sha256
from make_g10_bundle import (CONFIGS, HERE, REGISTRY, build_registers, load_json, primary,
                             require, run_g10, unit_input)
from analyze import paired

MASK32 = 0xFFFFFFFF


def u32(value):
    return type(value) is int and 0 <= value <= MASK32


def frame(h, row, K, previous_stamp):
    words, stamps = row["words"], row["ts"]
    require(len(words) == len(stamps) == K + 6 and all(map(u32, words + stamps)), "malformed frame")
    require((words[0], words[1], words[K + 3]) ==
            (0xF3000000 | h, 0xF2000000 | h, 0xF4000000 | h), "bad F3/F2/F4 markers or hop index")
    stamps_with_prev = stamps if previous_stamp is None else [previous_stamp] + stamps
    require(all(0 < ((b - a) & MASK32) < (1 << 31) for a, b in zip(stamps_with_prev, stamps_with_prev[1:])),
            "out-of-order hardware timestamps")
    logits = [w if w < (1 << 31) else w - (1 << 32) for w in words[2:2 + K]]
    return logits, words[K + 2], (stamps[K + 2] - stamps[0]) & MASK32


def verify_segment(si, segment, rows, receipts, record, K, x, oracle):
    unit, _, count, nh = segment
    label = unit
    hop = record["hop"]
    b6 = record["config"] == "B6"
    require(len(rows) == nh, f"{label}: got {len(rows)} of {nh} hops")
    require(receipts["seg"] == si and receipts["unit"] == unit and receipts["hops"] == nh,
            f"{label}: seg_end identity mismatch")
    require(receipts["boot_ok"] is True and receipts["error"] is None and receipts["partial"] == [],
            f"{label}: failed segment: {receipts['error']}")
    status = int(receipts["status"], 16)
    require(u32(status) and status & (BAD_STATUS | 0x10A) == 0x100, f"{label}: bad final status")
    require(u32(int(receipts["program_status"], 16)), f"{label}: invalid program status")
    require(receipts["hw_count"] == receipts["drained_words"] == nh * (K + 6) + int(b6),
            f"{label}: output word count mismatch")
    require(receipts["hw_consumed"] == receipts["hw_pushed"] == receipts["sent_words"] == count,
            f"{label}: input word count mismatch")
    require(receipts["host_crc"] == receipts["hw_crc"], f"{label}: host/hardware CRC mismatch")
    cycles, busy = receipts["hw_cycles"], receipts["hw_seq_busy"]
    require(type(cycles) is int and 0 < cycles < 1 << 64 and u32(busy) and busy <= cycles,
            f"{label}: invalid hardware cycle counters")
    crc, prev_stamp, prev_header, prev_busy, prev_jobs = 0, None, None, 0, 0
    elapsed = rows[0]["ts"][0] if cycles <= MASK32 else 0
    for h, row in enumerate(rows):
        require((row["seg"], row["unit"], row["hop_index"]) == (si, unit, h),
                f"{label}: unexpected hop identity at {h}")
        try:
            logits, cls, l2 = frame(h, row, K, prev_stamp)
        except ValueError as exc:
            raise ValueError(f"{label} hop {h}: {exc}") from exc
        stamps, words = row["ts"], row["words"]
        elapsed += (stamps[-1] - (stamps[0] if prev_stamp is None else prev_stamp)) & MASK32
        require(elapsed < cycles, f"{label} hop {h}: timestamps exceed hardware run cycles")
        t_end = (h + 1) * hop - 1
        ref = oracle.window(x[:t_end + 1], t_end)
        require(logits == [int(v) for v in ref["logits"]], f"{label} hop {h}: logit mismatch")
        require(cls == ref["cls"], f"{label} hop {h}: class mismatch")
        crc = zlib.crc32(struct.pack(f"<{K + 6}I", *words), crc)
        record["l2"].append(l2)
        record["l3"].append(None if prev_header is None else (stamps[1] - prev_header) & MASK32)
        record["l0"].append((words[-2] - prev_busy) & MASK32)
        record["jobs"].append((words[-1] - prev_jobs) & MASK32)
        prev_stamp, prev_header, prev_busy, prev_jobs = stamps[-1], stamps[1], words[-2], words[-1]
    terminal = receipts["terminal"]
    if b6:
        require(terminal is not None and terminal["word"] == (0xF3000000 | nh) and u32(terminal["ts"]),
                f"{label}: invalid B6 terminal stamp")
        gap = (terminal["ts"] - prev_stamp) & MASK32
        require(0 < gap < (1 << 31) and elapsed + gap < cycles, f"{label}: invalid B6 terminal timestamp")
        crc = zlib.crc32(struct.pack("<I", terminal["word"]), crc)
    else:
        require(terminal is None, f"{label}: unexpected terminal stamp")
    require(receipts["host_crc"] == receipts["hw_crc"] == f"{crc:08x}", f"{label}: host/hardware CRC mismatch")


def compare_sim(root, record):
    cfg, key, hop, unit = (record[k] for k in ("config", "model", "hop", "unit"))
    sim = load_json(root / f"{cfg}_{key}_{hop}_{unit}.json")
    require((sim["config"], sim["model"], sim["hop"], sim["unit"], sim["status"], sim["exact"]) ==
            (cfg, key, hop, unit, "OK", True), f"{unit}: wrong SIM record identity or status")
    require(len(sim["l2"]) == len(record["l2"]), f"{unit}: SIM hop count mismatch")
    differing = [i for i, (a, b) in enumerate(zip(record["l2"], sim["l2"])) if a != b]
    return dict(equal=len(sim["l2"]) - len(differing), differing=len(differing), differing_hops=differing)


def verify(bundle, receipt_path, sim_records=None):
    bundle, receipt_path = Path(bundle), Path(receipt_path)
    if sim_records is not None:
        sim_records = Path(sim_records)
        if (sim_records / "runs").is_dir():
            sim_records /= "runs"
    result = dict(verdict="FAIL", evidence_class="BOARD_MEASURED", errors=[], records=[])
    try:
        reg, man, job = load_json(REGISTRY), load_json(bundle / "manifest.json"), load_json(bundle / "job.json")
        key, hop, units, model_path = primary(reg)
        model = load_json(model_path)
        cfg, K = man["cfg"], len(model["fc2"]["bias"])
        require(cfg in CONFIGS, "wrong configuration")
        flags, params, mode = run_g10.config(cfg, model)
        require((man["model"], man["model_sha256"], man["registry_sha256"]) ==
                (key, sha256(model_path), sha256(REGISTRY)), "model or registry identity mismatch")
        require((man["fw_flags"], man["rtl_params"]) == (flags, params), "configuration identity mismatch")
        build = man["build_result"]
        require(build["tag"] == man["build"], "build identity mismatch")
        cand, packed = build_registers(build, params)
        mirror = HERE / "bundles" / f"{cfg}_{man['build']}_primary.json"
        require(Path(man["build"]).name == man["build"], "invalid build tag")
        if mirror.is_file():
            require(load_json(mirror) == man, "bundle manifest differs from the PC copy")
        require((job["hop"], job["K"], job["fw"]) == (hop, K, K + 6), "wrong job dimensions")
        require(job.get("terminal_f3", False) is (cfg == "B6"), "wrong terminal-stamp policy")
        segments = job["segments"]
        selected = [segment[0] for segment in segments]
        require(selected and selected == [unit for unit in units if unit in selected],
                "job segments differ from registry order")
        names = list(FILES)
        if "segment_images" in job:
            expected = [[f"seg{si}_{name}" for name in IMAGES] for si in range(len(segments))]
            require(job["segment_images"] == expected, "invalid per-segment image map")
            names.extend(name for group in expected for name in group)
        require(set(man["sha256"]) == set(names), "manifest file set mismatch")
        for name in names:
            require(sha256(bundle / name) == man["sha256"][name], f"file identity mismatch: {name}")
        for ext in ("bit", "hwh"):
            require(man["sha256"][f"fv2.{ext}"] == build[f"{ext}_sha256"], f"routed {ext} identity mismatch")
        result.update(config=cfg, bundle=man["tag"], manifest=man, fclk0_mhz=None)
        stream = (bundle / "stream.bin").read_bytes()
        with receipt_path.open(encoding="utf-8") as f, TemporaryDirectory(prefix=".g10_verify_", dir=HERE) as scratch:
            lines = (json.loads(line) for line in f if line.strip())
            begin, mmio = next(lines), next(lines)
            regs = dict(id=PL_ID, cand=cand, params=packed)
            require(begin["t"] == "begin" and begin["sha256"] == man["sha256"] and begin["job"] == job and
                    begin["job_sha256"] == man["sha256"]["job.json"] and begin["regs"] == regs,
                    "host file, job or PL identity mismatch")
            clock = begin["fclk0_mhz"]
            require(type(clock) in (float, int) and abs(clock - build["actual_mhz"]) <= 0.5, "PL clock mismatch")
            require(mmio == dict(t="mmio_check", ok=True, in_pushed=1, in_level=1), "MMIO self-check failed")
            result.update(fclk0_mhz=clock, host=begin["host"], regs=regs)
            oracle = run_g10.Oracle(model)
            offset = 0
            for si, (unit, at, n_words, n_hops) in enumerate(segments):
                segment = segments[si]
                record = dict(config=cfg, model=key, hop=hop, unit=unit, status="ERROR", exact=False,
                              l2=[], l3=[], l0=[], jobs=[], evidence_class="BOARD_MEASURED",
                              l2_host_limited=cfg == "B6")
                result["records"].append(record)
                _, x, nh = unit_input(reg, key, unit, hop, model, scratch)
                expected = np.asarray(run_g10.sensor_words(x, hop, nh, mode), dtype="<u4")
                require((at, n_words, n_hops) == (offset, len(expected), nh), f"{unit}: incorrect segment dimensions")
                offset += n_words
                require(stream[4 * at:4 * offset] == expected.tobytes(), f"{unit}: bundle stream differs from frozen input")
                rows, row = [], next(lines)
                while row["t"] == "hop":
                    rows.append(row)
                    require(len(rows) <= nh, f"{unit}: extra hop lines")
                    row = next(lines)
                require(row["t"] == "seg_end", f"{unit}: missing seg_end")
                try:
                    verify_segment(si, segment, rows, row, record, K, x, oracle)
                    record.update(status="OK", exact=True)
                    if sim_records is not None:
                        record["sim_l2"] = compare_sim(sim_records, record)
                except (ValueError, KeyError, TypeError, IndexError) as exc:
                    result["errors"].append(str(exc))
                    if not record["exact"]:
                        record["status"] = "MISMATCH"
            require(len(stream) == 4 * offset, "trailing bundle stream data")
            end = next(lines)
            require(end["t"] == "end" and end["ok"] is True and next(lines, None) is None,
                    "run failed or trailing receipt entries")
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as exc:
        result["errors"].append(str(exc) or "receipts ended early")
    if sim_records is not None:
        comparisons = [r["sim_l2"] for r in result["records"] if "sim_l2" in r]
        result["sim_l2"] = {k: sum(r[k] for r in comparisons) for k in ("equal", "differing")}
    if not result["errors"]:
        result["verdict"] = "PASS"
    return result


def pair(b7, b10):
    key, hop, units, _ = primary(load_json(REGISTRY))
    require((b7["config"], b10["config"]) == ("B7", "B10"), "pair expects B7 then B10")
    require(all(r["verdict"] == "PASS" and r["evidence_class"] == "BOARD_MEASURED" for r in (b7, b10)),
            "pair requires two verified board runs")
    require(b7["manifest"]["sha256"]["fv2.bit"] == b10["manifest"]["sha256"]["fv2.bit"] and
            abs(b7["fclk0_mhz"] - b10["fclk0_mhz"]) <= 0.5, "pair requires the same bitstream and clock")
    runs = {}
    for source in (b7, b10):
        for r in source["records"]:
            require(r["config"] == source["config"] and (r["model"], r["hop"]) == (key, hop) and
                    r["unit"] in units and r["exact"] is True and r["status"] == "OK" and
                    r["l2_host_limited"] is False, "invalid paired record")
            k = (r["config"], key, hop, r["unit"])
            require(k not in runs and all(u32(v) and v > 0 for v in r["l2"]), "duplicate or invalid paired record")
            runs[k] = r
    return paired(runs, "B7", "B10", key, hop, units)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", nargs=2, metavar=("B7_OUT", "B10_OUT"))
    parser.add_argument("--sim-records", type=Path)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.pair and not args.files and args.sim_records is None:
        print(json.dumps(pair(*map(load_json, args.pair)), indent=1))
        return 0
    if args.pair or len(args.files) != 3:
        parser.error("provide <bundle dir> <receipts.jsonl> <out.json> or --pair <B7 out.json> <B10 out.json>")
    bundle, receipts, out = args.files
    result = verify(bundle, receipts, args.sim_records)
    with out.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k in ("verdict", "bundle", "errors", "sim_l2")}))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
