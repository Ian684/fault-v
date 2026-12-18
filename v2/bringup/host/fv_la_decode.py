"""Decode LA hex, MSB first: [trap_cause] fault_addr fault_pc debug_status."""
import argparse
import re

CAUSES = ("NONE", "ILLEGAL", "INSTR_ALIGN", "FETCH_ACCESS", "LOAD_ALIGN",
          "STORE_ALIGN", "LOAD_ACCESS", "STORE_ACCESS", "ECALL", "EBREAK", "INTERNAL")


def decode(capture):
    digits = re.sub("^0[xX]", "", capture).replace("_", "")
    if not re.fullmatch(r"(?:[a-fA-F0-9]{8}){3,4}", digits):
        raise ValueError("expected 24 or 32 hex digits including leading zeros")
    status, pc, addr, *trap = [int(digits[i-8:i], 16) for i in range(len(digits), 0, -8)]
    cause = (status >> 9) & 15
    name = CAUSES[cause] if cause < len(CAUSES) else "RESERVED"
    result = (f"halted={(status >> 2) & 1} program_status={status & 3} "
              f"halt_cause={cause}({name}) fault_pc=0x{pc:08x} fault_addr=0x{addr:08x}")
    if trap:
        result += (f" trap_cause=0x{trap[0]:08x} interrupt={trap[0] >> 31}"
                   f" code={trap[0] & 0x7fffffff}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    args = parser.parse_args()
    try:
        print(decode(args.capture))
    except ValueError as exc:
        parser.error(str(exc))
