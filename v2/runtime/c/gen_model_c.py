"""Convert a faultv2 model JSON into a C source defining `const fv2_model FV2_MODEL` (data only; no compute code)."""
import json
import sys


def arr(name, ctype, vals):
    return f"static const {ctype} {name}[{len(vals)}] = {{{', '.join(str(int(v)) for v in vals)}}};\n"


def flat(x):
    out = []
    for v in x:
        out.extend(flat(v) if isinstance(v, list) else [v])
    return out


def main(src, dst):
    m = json.load(open(src))
    S, cum = 1, []
    for c in m["convs"]:
        S *= c["s"]
        cum.append(S)
    T = m["arch"]["window"] // S
    caps = []
    for li, c in enumerate(m["convs"]):
        if li + 1 < len(m["convs"]):
            nx = m["convs"][li + 1]
            caps.append(2 * (nx["k"] + nx["s"] * (S // cum[li + 1])))
        else:
            caps.append(T)
    assert max(caps) <= 160, caps
    out = ['#include "fv2_ref.h"\n']
    for li, c in enumerate(m["convs"]):
        out.append(arr(f"w{li}", "int8_t", flat(c["weight"])))
        out.append(arr(f"b{li}", "int32_t", c["bias"]))
    out.append(arr("fc1w", "int8_t", flat(m["fc1"]["weight"])))
    out.append(arr("fc1b", "int32_t", m["fc1"]["bias"]))
    out.append(arr("fc2w", "int8_t", flat(m["fc2"]["weight"])))
    out.append(arr("fc2b", "int32_t", m["fc2"]["bias"]))
    convs = ", ".join(f"{{{c['cin']}, {c['cout']}, {c['k']}, {c['s']}, w{li}, b{li}, {c['M']}, {c['shift']}}}"
                      for li, c in enumerate(m["convs"]))
    gap = 1 if m["fc1"].get("input") == "frame_sum" else 0
    out.append(f"const fv2_model FV2_MODEL = {{{len(m['convs'])}, {T}, {len(m['fc1']['bias'])}, "
               f"{len(m['fc2']['bias'])}, {gap}, {{{convs}}}, fc1w, fc1b, {m['fc1']['M']}, {m['fc1']['shift']}, "
               f"fc2w, fc2b, {{{', '.join(map(str, caps))}}}}};\n")
    open(dst, "w").write("".join(out))
    print(f"wrote {dst}: T={T} caps={caps} gap={gap}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
