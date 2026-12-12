"""fv2c guards against models the sequencer cannot run (Codex review r1 t4 #1, #2, #9; docs/reviews/CODEX_R1_TRIAGE.md).

Each case is a synthetic model that the pre-guard fv2c accepted. Run: python verify/tools/test_fv2c_guards.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import fv2c  # noqa: E402


def model(convs, window, H, K=4, gap=False):
    """convs: list of (k, s, cout). Zero weights; shapes as fv2c expects."""
    cl, cin = [], 1
    for k, s, cout in convs:
        cl.append(dict(k=k, s=s, cout=cout, weight=[[[0] * k for _ in range(cin)] for _ in range(cout)],
                       bias=[0] * cout, M=1, shift=0))
        cin = cout
    S = 1
    for _, s, _ in convs:
        S *= s
    T = window // S
    fin = cin if gap else T * cin
    f1 = dict(weight=[[0] * fin for _ in range(H)], bias=[0] * H, M=1, shift=0)
    if gap:
        f1["input"] = "frame_sum"
    return dict(arch=dict(window=window), convs=cl, fc1=f1, fc2=dict(weight=[[0] * H for _ in range(K)], bias=[0] * K))


def expect(name, m, hop, needle, cert=None):
    try:
        fv2c.compile_model(m, hop, 1, 16, 2048, cert)
    except fv2c.CompileError as e:
        assert needle in str(e), f"{name}: wrong reason: {e}"
        print(f"PASS {name}: {e}")
        return
    raise AssertionError(f"{name}: accepted, expected a rejection containing {needle!r}")


def main():
    # baseline: a small legal flat model compiles (so the cases below fail only on their guard)
    fv2c.compile_model(model([(4, 4, 8)], 64, 16), 16, 1, 16, 2048, None)
    fv2c.compile_model(model([(4, 4, 8)], 64, 16), 16, 1, 16, 2048, 0)
    print("PASS baseline: legal flat model compiles, with and without cert")
    # t4 #9: conv0 stride 2 makes the CONV window start at a non-word byte offset of ring 0 (ALIGN)
    expect("align_conv0_stride2", model([(4, 2, 4)], 4, 4), 4, "multiple of 4")
    # t4 #2: frame bytes 256 (conv0 Cout = 256) truncate in the 8-bit r_fb
    expect("ring_fb_256", model([(4, 4, 256)], 8, 4), 4, "8-bit sequencer field")
    # t4 #2: flat head advance hop/S = 256 truncates in the 8-bit l_s
    expect("flat_adv_256", model([(4, 4, 4)], 1024, 4), 1024, "8-bit sequencer field")
    # t4 #1: a CERT head with H != CH = 16 deadlocks in S_CDRAIN
    expect("cert_h_20", model([(4, 4, 8)], 64, 20), 16, "CH = 16", cert=0)
    print("ALL PASS")


if __name__ == "__main__":
    main()
