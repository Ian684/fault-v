"""Make a mutant: copy <src> to <out> with exactly one occurrence of <old> replaced by <new> (marked /* MUTANT */).

  python mkmut.py <src> <out> <old> <new>
Fails if <old> does not occur exactly once, so a mutant can never silently equal the original.
"""
import sys

src, out, old, new = sys.argv[1:5]
s = open(src).read()
assert s.count(old) == 1, (out, old)
open(out, "w", newline="\n").write(s.replace(old, new + "  /* MUTANT */"))
print("ok", out)
