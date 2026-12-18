"""Frame a Fault-V IMEM image for UART boot. No serial access in dry runs."""
import argparse
from pathlib import Path
import re
import struct
import zlib


def read_image(path):
    if path.suffix.lower() == ".bin":
        return path.read_bytes()
    if path.suffix.lower() != ".hex":
        raise ValueError("expected .bin or .hex")
    tokens = path.read_text(encoding="ascii").split()
    widths = {len(t) for t in tokens}
    if widths not in ({2}, {8}) or any(not re.fullmatch("[0-9a-fA-F]+", t) for t in tokens):
        raise ValueError("use uniform two-digit bytes or eight-digit words")
    return b"".join(int(t, 16).to_bytes(len(t) // 2, "little") for t in tokens)


def build_frame(payload):
    if not 4 <= len(payload) <= 16384 or len(payload) % 4:
        raise ValueError("image must contain 1..4096 whole 32-bit words")
    header = struct.pack("<4sH", b"FV\x01\x00", len(payload) // 4)
    return header + payload + struct.pack("<I", zlib.crc32(payload))


def corrupt_crc(frame):
    return frame[:-4] + bytes([frame[-4] ^ 1]) + frame[-3:]


def self_test():
    # Frozen h2c_boot.py packet(False) and packet(True), independent of cocotb.
    images = Path(__file__).resolve().parents[1] / "images"
    frame = build_frame(read_image(images / "k.hex"))
    prefix = bytes.fromhex("465601000400 b7000020 1301b004 23a02010 6f000000")
    if frame != prefix + bytes.fromhex("01a99052") or corrupt_crc(frame) != prefix + bytes.fromhex("00a99052"):
        raise AssertionError("K packet mismatch")
    if build_frame(read_image(images / "echo.hex"))[-4:] != bytes.fromhex("e96c4459"):
        raise AssertionError("echo CRC mismatch")
    if build_frame(bytes(16384))[4:6] != b"\x00\x10":
        raise AssertionError("full IMEM length")
    for size in (0, 3, 5, 16388):
        try:
            build_frame(bytes(size))
        except ValueError:
            continue
        raise AssertionError(size)
    print("PASS boot")


def send(port, baud, frame):
    try:
        import serial
    except ImportError:
        raise RuntimeError("live transmission requires pyserial") from None
    with serial.Serial(port, baudrate=baud, bytesize=8, parity="N", stopbits=1) as uart:
        if uart.write(frame) != len(frame):
            raise OSError("short UART write")
        uart.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", nargs="?", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", type=Path, metavar="NEW_FILE")
    mode.add_argument("--port")
    mode.add_argument("--self-test", action="store_true")
    parser.add_argument("--baud", type=int, help="actual WB clock in Hz divided by 217")
    parser.add_argument("--bad-crc", action="store_true", help="flip CRC bit zero for negative control")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.image or (args.port is not None and (not args.port or not args.baud or args.baud <= 0)):
        parser.error("image required, live send also needs a port and positive --baud")
    try:
        frame = build_frame(read_image(args.image))
        if args.bad_crc:
            frame = corrupt_crc(frame)
        if args.dry_run:
            with args.dry_run.open("xb") as output:
                output.write(frame)
        else:
            send(args.port, args.baud, frame)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"{len(frame)} bytes, wire CRC {frame[-4:].hex()}")


if __name__ == "__main__":
    main()
