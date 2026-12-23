"""Test-pattern generator, decompressor, compactor: python3 gen.py <chains> <channels in> <channels out> <warm-up> <out prefix>
Writes <prefix>.cfg (for lbist.cpp), <prefix>.svh (functions of the RTL) and <prefix>_def.svh (widths and the chain ports of the core).
Checks that the polynomial is primitive and that no two chains see the same sequence within DIST shifts, so neighbouring chains and
patterns are not copies of each other.
"""
import random
import sys

W, DIST = 64, 8192
POLY = 1 << 63 | 1 << 61 | 1 << 60 | 1  # x^64 + x^63 + x^61 + x^60 + 1, stepped as s = s << 1 ^ (msb ? POLY : 0)
MASK = (1 << W) - 1
ORDER = [3, 5, 17, 257, 641, 65537, 6700417]


def step(s):
    return (s << 1 & MASK) ^ (POLY if s >> W - 1 else 0)


def primitive():
    """The step matrix T has order 2^64 - 1: T^(2^64 - 1) = 1 and no smaller divisor does it."""
    ident = [1 << i for i in range(W)]

    def mul(a, b):  # columns; a after b
        out = []
        for c in b:
            r, i = 0, 0
            while c:
                if c & 1:
                    r ^= a[i]
                c >>= 1
                i += 1
            out.append(r)
        return out

    def power(e):
        r, x = ident, [step(1 << i) for i in range(W)]
        while e:
            if e & 1:
                r = mul(x, r)
            x = mul(x, x)
            e >>= 1
        return r
    n = 2 ** W - 1
    p = 1
    for q in ORDER:
        p *= q
    assert p == n
    return power(n) == ident and all(power(n // q) != ident for q in ORDER)


def later(r):
    """Row r' with r'(s) = r(step(s)): the same output one step later."""
    return r >> 1 | (bin(r & POLY).count("1") & 1) << W - 1


def earlier(r):
    high = r << 1 & MASK
    return high | (r >> W - 1) ^ (bin(high & POLY).count("1") & 1)


def shifter(chains):
    rng, used, rows = random.Random(9041), set(), []
    while len(rows) < chains:
        taps = sorted(rng.sample(range(W), 3))
        r = sum(1 << t for t in taps)
        if r in used:
            continue
        rows.append(taps)
        a = b = r
        used.add(r)
        for _ in range(DIST):
            a, b = later(a), earlier(b)
            used |= {a, b}
    return rows


def main():
    chains, cin, cout, warm = map(int, sys.argv[1:5])
    assert primitive(), "not primitive"
    r = 0x123456789ABCDEF1
    assert earlier(later(r)) == r and bin(later(r) & r).count("1") & 1 == bin(r & step(r)).count("1") & 1
    rows = shifter(chains)
    inj = [[(m * 16 + c * (16 // cin)) % W for m in range(4)] for c in range(cin)]
    with open(sys.argv[5] + ".cfg", "w") as f:
        f.write(f"{chains} {cin} {cout} {warm} {POLY:x}\n")
        f.writelines("%d %d %d\n" % tuple(t) for t in rows)
        f.writelines("%d %d %d %d\n" % tuple(i) for i in inj)
    with open(sys.argv[5] + ".svh", "w") as f:
        f.write(f"localparam int CH = {chains}, CIN = {cin}, COUT = {cout};\nlocalparam logic [63:0] POLY = 64'h{POLY:x};\n")
        f.write("function automatic logic [CH-1:0] spread(input logic [63:0] s);  // phase shifter\n    spread = {" + ",\n        ".join(f"s[{a}] ^ s[{b}] ^ s[{c}]" for a, b, c in reversed(rows)) + "};\nendfunction\n")
        at = {p: c for c, ps in enumerate(inj) for p in ps}
        f.write("function automatic logic [63:0] inject(input logic [CIN-1:0] c);\n    inject = {" + ", ".join(f"c[{at[b]}]" if b in at else "1'b0" for b in reversed(range(W))) + "};\nendfunction\n")
        f.write("function automatic logic [COUT-1:0] fold(input logic [CH-1:0] o);  // space compactor\n    fold = {" + ",\n        ".join(" ^ ".join(f"o[{i}]" for i in range(k, chains, cout)) for k in reversed(range(cout))) + "};\nendfunction\n")
    with open(sys.argv[5] + "_def.svh", "w") as f:
        f.write(f"`define H2L_CH {chains}\n`define H2L_CIN {cin}\n`define H2L_COUT {cout}\n`define H2L_CHAINS " + ", ".join(f".scan_in_{i}(scan_in[{i}]), .scan_out_{i}(scan_out[{i}])" for i in range(chains)) + "\n")
    print(f"primitive polynomial, {chains} chains at least {DIST} shifts apart, {cin} channels in, {cout} out, warm-up {warm}")


if __name__ == "__main__":
    main()
