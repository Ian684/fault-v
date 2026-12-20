import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ROOT, ORDER, frozen, read
from g10b.runner import run
from g10b.session import start, check_streams


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--overhead", action="store_true")
    args = parser.parse_args()
    reg = frozen()
    manifest = check_streams(reg, "test")
    out = ROOT / "frozen"
    start(out, reg, manifest, args.overhead)
    for cfg, m, h, rank in read(ORDER)["order"]:
        u = manifest["units"][rank]
        run(out / "runs", reg, (cfg, m, h, u), ROOT / "test" / m / f"{u}.npy", args.overhead)


if __name__ == "__main__":
    main()
