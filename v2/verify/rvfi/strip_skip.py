"""abc bmc3 rejects sby's 'skip' option; drop it (assertions are then checked at every step, which is stricter)."""
import glob
for f in glob.glob("checks/*.sby"):
    lines = open(f).read().splitlines(keepends=True)
    open(f, "w").write("".join(l for l in lines if not l.startswith("skip ")))
