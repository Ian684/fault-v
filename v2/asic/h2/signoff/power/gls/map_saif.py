"""Expand xsim flat nets into OpenSTA instance pin activity using so2 connectivity."""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expand(folder):
    meta = json.loads((folder / "meta.json").read_text())
    netlist = next(Path(p) for p in meta["hashes"] if p.endswith(".nl.v"))
    assert digest(netlist) == meta["hashes"][str(netlist)]
    nl = netlist.read_text()
    cells = re.findall(r"^ sky130_\w+ (\\?\S+) +\(([^;]*)\);", nl, re.M)
    assert len(cells) == 317265
    stats = {}
    for kind, cycles in (("active", 20938), ("idle", 1000)):
        raw = folder / (kind + ".saif")
        assert digest(raw) == meta["saif"][raw.name]
        lines = raw.read_text().splitlines()
        assert f"   (DURATION  {cycles*40000})" in lines
        nets = {}
        for row in lines[14:-4]:
            name, activity = row.strip()[1:-1].split(" ", 1)
            nets[name.replace("\\", "")] = activity
        assert len(nets) == 82733 + 108 and f"(TC {2*cycles})" in nets["clk"]
        dest = folder / (kind + ".pins.saif.gz")
        pins = instances = 0
        with dest.open("wb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, compresslevel=5) as f:
            f.write(("\n".join(lines[:-3]) + "\n").encode())
            for inst, body in cells:
                if not body.strip():
                    continue
                name = inst.lstrip("\\").replace("[", "\\[").replace("]", "\\]")
                entries = []
                for port, arg in re.findall(r"\.(\w+)\(([^)]*)\)", body):
                    # Concatenations in so2 are MSB first. Both SRAM data and address buses end at bit 0.
                    wires = arg.strip().strip("{}").split(",")
                    for i, wire in enumerate(reversed(wires)):
                        pin = port if len(wires) == 1 else f"{port}\\[{i}\\]"
                        activity = nets[wire.strip().lstrip("\\")]
                        entries.append(f"({pin} {activity})")
                assert entries and len(re.findall(r"\.\w+\(", body)) == body.count("(")
                f.write((f"(INSTANCE {name} (NET\n" + "\n".join(entries) + "))\n").encode())
                instances += 1
                pins += len(entries)
            f.write(b")))\n")
        stats[dest.name] = dict(sha256=digest(dest), nets=len(nets), pins=pins, instances=instances,
                                toggling=sum("(TC 0)" not in v for v in nets.values()))
    meta.update(mapped=stats, mapper_sha256=digest(Path(__file__)))
    (folder / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    expand(Path(sys.argv[1]))
