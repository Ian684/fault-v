import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ADR, DATA, ORDER, REG, ROOT, clean, git, locks, order, read, save, sha
from g10b.gate import gate
from g10b.make_streams import data


def main():
    reg = read(REG)
    if reg["frozen"] or not re.search(r"(?m)^- \*\*Status:\*\* REGISTERED\b", ADR.read_text(encoding="utf8")):
        raise SystemExit("stage 1 must be REGISTERED and stage 2 unfrozen")
    clean()
    if (reg["configs"] != ["B10", "B7", "B6"] or reg["hops"] != [32, 64, 128, 256]
            or reg["units"] != 30 or reg["order_seed"] != 20261209
            or reg["primary"]["model"] not in reg["models"] or reg["primary"]["hop"] != 32):
        raise SystemExit("invalid registration")
    for p in reg["models"].values():
        git("ls-files", "--error-unmatch", "v2/" + p)
    gate(ROOT / "gate", reg, verify=True)
    if (sha(DATA / "ptbxl/zip/ptb-xl-1.0.3.zip") != reg["dataset"]["zip_sha256"]
            or sha(Path(data.DATA_DIR) / "SHA256SUMS.txt") != reg["dataset"]["sums_sha256"]):
        raise SystemExit("dataset hash mismatch")
    save(ORDER, order(reg))
    reg.update(frozen=True, frozen_at_commit=git("rev-parse", "HEAD"), locks=locks(reg),
               order_sha256=sha(ORDER), gate_sha256=sha(ROOT / "gate/gate.json"))
    save(REG, reg)
    print("Commit registry.json and run_order.json before making test streams.")


if __name__ == "__main__":
    main()
