"""Regenerate verify/state/mutants/*.sv against the current rtl/state/fv2_seq.sv.

Each existing mutant carries exactly one line marked /* MUTANT */. The line it replaced is found by diffing the
mutant against the current source (the changed hunk that holds the marker); the mutation is reapplied with the
same single-occurrence check as mkmut.py, so the other, stale lines of an old mutant are refreshed.
"""
import difflib, glob, os
here = os.path.dirname(os.path.abspath(__file__))
v2 = os.path.dirname(here)
src_p = os.path.join(v2, "rtl", "state", "fv2_seq.sv")
src = open(src_p).read()
sl = src.splitlines()
for mp in sorted(glob.glob(os.path.join(v2, "verify", "state", "mutants", "*.sv"))):
    ml = open(mp).read().splitlines()
    done = False
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sl, ml, autojunk=False).get_opcodes():
        if tag == "replace" and any("/* MUTANT */" in l for l in ml[j1:j2]):
            new = [l for l in ml[j1:j2] if "/* MUTANT */" in l]
            assert len(new) == 1 and i2 - i1 >= 1, mp
            # the original line is the one in the source hunk closest in text to the mutant line
            old = max(sl[i1:i2], key=lambda l: difflib.SequenceMatcher(None, l, new[0]).ratio())
            body = new[0].replace("  /* MUTANT */", "")
            # keep the shared prefix/suffix so the mutation is the minimal substring change
            p = 0
            while p < min(len(old), len(body)) and old[p] == body[p]: p += 1
            s = 0
            while s < min(len(old), len(body)) - p and old[-1 - s] == body[-1 - s]: s += 1
            o_sub, n_sub = old[p:len(old) - s], body[p:len(body) - s]
            line_new = old[:p] + n_sub + old[len(old) - s:]
            assert src.count(old + "\n") == 1, (mp, old)
            out = src.replace(old + "\n", line_new + "  /* MUTANT */\n")
            open(mp, "w", newline="\n").write(out)
            print(os.path.basename(mp), "|", o_sub.strip(), "->", n_sub.strip())
            done = True
            break
    assert done, mp
