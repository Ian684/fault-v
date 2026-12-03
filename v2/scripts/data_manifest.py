"""E06: dataset split manifests + leakage checks (group overlap must be 0) for CWRU fault9 and Speech Commands kws10.

Writes v2/models/manifests/{cwru_fault9,speech_kws10}.json. Data stays outside the repo (license / redistribution).
"""
import collections
import hashlib
import importlib.util
import json
import os
import sys

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
import data as cwru  # noqa: E402

spec = importlib.util.spec_from_file_location("sd", os.path.join(V2, "models", "speech_pilot", "data.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)
OUT = os.path.join(V2, "models", "manifests")


def sha_text(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def cwru_manifest():
    classes, files = cwru.CLASSSETS["fault9"]
    rows = []
    for ci, c in enumerate(classes):
        for load, fid in enumerate(files[c]):
            split = [s for s, loads in cwru.SPLIT_LOADS.items() if load in loads][0]
            path = os.path.join(cwru.DATA_DIR, f"{fid}.mat")
            rows.append(dict(file=f"{fid}.mat", sha256=cwru.sha256(path), cls=c, label=ci, load_hp=load,
                             group=f"{c}/load{load}/file{fid}", split=split))
    groups = collections.defaultdict(set)
    for r in rows:
        groups[r["split"]].add(r["group"])
    files_by = collections.defaultdict(set)
    for r in rows:
        files_by[r["split"]].add(r["file"])
    overlap = {f"{a}-{b}": len(groups[a] & groups[b]) for a, b in [("train", "tune"), ("train", "test"), ("tune", "test")]}
    file_overlap = {f"{a}-{b}": len(files_by[a] & files_by[b]) for a, b in [("train", "tune"), ("train", "test"), ("tune", "test")]}
    return dict(dataset="CWRU Bearing Data Center, 12k drive-end, fault9 (no normal class)",
                source="https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data",
                license="NOT STATED on the CWRU pages read 2026-12-03 (only a university copyright footer); data is "
                        "not redistributed; human to confirm terms before any publication",
                grouping="recording (= one motor load per class); split by load BEFORE windowing",
                split_rule={k: v for k, v in cwru.SPLIT_LOADS.items()}, files=rows,
                group_overlap=overlap, file_overlap=file_overlap,
                counts={s: len(g) for s, g in groups.items()},
                limitations=["one recording per class per load: test = 9 recordings",
                             "classes differ also by load-independent artefacts of single recordings"])


def speech_manifest():
    val_path = os.path.join(sd.DATA_DIR, "validation_list.txt")
    test_path = os.path.join(sd.DATA_DIR, "testing_list.txt")
    files = {s: sd.files(s) for s in ("train", "tune")}
    val, test = sd._lists()
    test_kws = [r for r in test if r.split("/")[0] in sd.CLASSES]
    spk = {s: {sd.speaker(r) for r, _ in files[s]} for s in files}
    spk["test"] = {sd.speaker(r) for r in test_kws}
    per_class = {s: dict(collections.Counter(sd.CLASSES[c] for _, c in files[s])) for s in files}
    per_class["test"] = dict(collections.Counter(r.split("/")[0] for r in test_kws))
    return dict(dataset="Google Speech Commands v0.02 (Warden 2018, arXiv:1804.03209), 10 keywords",
                archive_sha256="af14739ee7dc311471de98f5f9d2c9191b18aedfe957f4a6ff791c709868ff58",
                license="CC BY 4.0 (LICENSE file in the archive); attribution required; audio not redistributed",
                split_rule="official validation_list.txt -> tune, testing_list.txt -> test (sealed), rest -> train; "
                           "lists assign by hash of the speaker id",
                list_sha256=dict(validation=sha_text(val_path), testing=sha_text(test_path)),
                clips={s: len(files[s]) for s in files} | {"test": len(test_kws)},
                speakers={s: len(v) for s, v in spk.items()},
                speaker_overlap={"train-tune": len(spk["train"] & spk["tune"]),
                                 "train-test": len(spk["train"] & spk["test"]),
                                 "tune-test": len(spk["tune"] & spk["test"])},
                per_class=per_class,
                train_cap_per_class_used=2000,
                limitations=["'unknown' and 'silence' classes excluded in the pilot",
                             "evaluation streams are concatenations of one speaker's clips (synthetic stream)"])


def paderborn_manifest():
    spec2 = importlib.util.spec_from_file_location("pu", os.path.join(V2, "models", "paderborn", "data.py"))
    pu = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(pu)
    root = os.path.dirname(pu.DATA_DIR)
    sums = dict(reversed(l.split()) for l in open(os.path.join(root, "SHA256SUMS")) if l.strip())
    sums = {k.lstrip("*"): v for k, v in sums.items()}
    groups = {k: set(v) for k, v in pu.SPLIT.items()}
    files = {}
    for split, bs in pu.SPLIT.items():
        for b in bs:   # names only, no signal is read (test stays sealed)
            names = sorted(f for f in os.listdir(os.path.join(pu.DATA_DIR, b)) if f.endswith(".mat"))
            files[b] = dict(split=split, label=pu.CLASSES[pu.LABEL[b[:2]]], archive=b + ".rar",
                            archive_sha256=sums.get(b + ".rar"), n_files=len(names),
                            conditions=sorted({"_".join(n.split("_")[:3]) for n in names}))
    return dict(dataset="Paderborn KAt-DataCenter bearing data (real damages + healthy), vibration_1",
                source="https://mb.uni-paderborn.de/en/kat/research/bearing-datacenter",
                license="CC BY-NC 4.0; non-commercial academic use permitted; citation required "
                        "(Lessmeier et al., PHME 2016). Human decision 2026-12-03: competition use acceptable.",
                sampling="64 kHz (Lessmeier et al., PHME 2016, p.7) -> 16 kHz resample_poly 1:4",
                grouping="bearing; split fixed before training (models/paderborn/data.py)",
                split={k: sorted(v) for k, v in groups.items()}, bearings=files,
                group_overlap={f"{a}-{b}": len(groups[a] & groups[b])
                               for a, b in [("train", "tune"), ("train", "test"), ("tune", "test")]},
                counts={k: len(v) for k, v in groups.items()},
                limitations=["file durations vary 4.00-4.10 s", "3 classes; artificial damages excluded"])


def main():
    os.makedirs(OUT, exist_ok=True)
    ok = True
    for name, fn in [("cwru_fault9", cwru_manifest), ("speech_kws10", speech_manifest),
                     ("paderborn_pu3", paderborn_manifest)]:
        m = fn()
        json.dump(m, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
        ov = m.get("group_overlap") or m.get("speaker_overlap")
        ok &= all(v == 0 for v in ov.values()) and all(v == 0 for v in m.get("file_overlap", {}).values())
        print(name, "overlap", ov, m.get("file_overlap", ""), m.get("counts", m.get("speakers")))
    print("LEAKAGE_CHECK", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
