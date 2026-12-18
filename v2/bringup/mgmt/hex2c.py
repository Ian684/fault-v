"""Write an H2C IMEM header to a new file. Only the WB stream program needs DMEM."""
import argparse
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "host"))
from fv_boot import read_image


def words(path):
    data = read_image(path)
    if not 4 <= len(data) <= 16384 or len(data) % 4:
        raise ValueError("expected 1..4096 whole IMEM words")
    return struct.unpack(f"<{len(data)//4}I", data)


def header(path):
    image = words(path)
    stream = image == words(HERE / "stream.hex")
    body = "".join(f"    0x{w:08x}u,\n" for w in image)
    return (f"#define STREAM_TEST {int(stream)}\n"
            "static const uint32_t image[] = {\n" + body + "};\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = header(args.image)
        with args.output.open("x", encoding="ascii") as out:
            out.write(result)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
