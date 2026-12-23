"""The firmware's sample counter over its whole range, for any running time (ADR-0038). SIM, about a minute. No RTL runs here.

  python fw2_long.py [case,...]      cases: see CASES. Writes work_fw2_long/result.json, exit code 0 when every case ends as CASES says.

runtime/fw2/fv2_main.c is built for the PC (gcc in WSL) with the real fv2c output of a model. Its registers are replaced by a model of the sequencer
(HOST below) that keeps true 64-bit counts. It checks every RUN and RELEASE argument modulo 2^16, writes random frames into the head ring at the true
slot, and compares the accumulators that the firmware computes from the ring with those of the true last T frames.
The firmware's counters repeat after 2^32 samples (total stride and frames are powers of two) or after 65536 windows (every other shape). Every run
covers the start, one whole period and the points where the counters go back, so what holds here holds for any running time.
wrap32.py runs the same firmware on the RTL, a few hops around one point only.
"""
import json
import os
import re
import subprocess
import sys

import run_soc
from wrap32 import F9, M

HERE, V2 = run_soc.HERE, run_soc.V2
WORK = os.path.join(HERE, "work_fw2_long")
FG = "-DFAST_GAP"
TRIAL = """#if (FV2_S & (FV2_S - 1)) || (FV2_T & (FV2_T - 1))
        if (t >= 2u * FV2_T * FV2_S * 65536u) t -= FV2_T * FV2_S * 65536u;
#endif"""
CASES = {  # name: (model of wrap32.py or (window, strides) for the bearing model, hop, flags, change of the firmware, result)
    "f9_fast": ("f9", 128, FG, None, "right"), "f9_plain": ("f9", 128, "", None, "right"), "pu3_fast": ("pu3", 256, FG, None, "right"),
    "ecg_fast": ("ecg", 64, FG, None, "right"), "kwsq_fast": ("kwsq", 256, FG, None, "right"), "kws1_fast": ("kws1", 256, FG, None, "right"),
    "flat": ("flat", 256, "", None, "right"), "flat96": ("flat96", 192, "", None, "right"),
    "t24_fast": ("t24", 128, FG, None, "right"), "t24_plain": ("t24", 128, "", None, "right"), "t24_restart": ("t24", 128, FG + " -DEPOCH_AT=50000", None, "right"),
    "s48_fast": ("s48", 192, FG, None, "right"), "s48_plain": ("s48", 192, "", None, "right"),
    "long_fast": ("long", 960, FG, None, "right"), "long_plain": ("long", 960, "", None, "right"),
    "s12_t5": ((60, (4, 3, 1)), 60, FG, None, "right"), "s72_t37": ((2664, (8, 3, 3)), 216, FG, None, "right"),
    "s96_t750": ((72000, (8, 4, 3)), 96, FG, None, "right"),        # 4.5 s at 16 kHz
    # controls: the test has to find each of these
    "f9_fast_old": ("f9", 128, FG, "line", "wrong"), "t24_fast_old": ("t24", 128, FG, "cut", "wrong"), "s48_plain_old": ("s48", 192, "", "cut", "wrong"),
    "long_fast_trial": ("long", 960, FG, "trial", "wrong"),         # the first general fix (2026-12-23), right only for windows below 32,768 samples
}
HOST = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include "fv2_model.h"
typedef unsigned long long u64;
static u64 n_in, frames, hops, limit = LIMIT; static unsigned dummy, rnd = 1, slot; static int sum[FV2_C], unit;
static void bad(const char *w, long long got, long long want) { printf("wrong hop %llu %s got %lld want %lld\n", hops, w, got, want); exit(1); }
static void seq_cmd(unsigned op, unsigned id, unsigned arg) {
    if (op == 0) { n_in = frames = slot = 0; memset((void *)(u64)FV2_RINGL_BASE, 0, FV2_T * FV2_C); memset(sum, 0, sizeof sum); }
    else if (op == 1) { if (arg != FV2_HOP) bad("INPUT", arg, FV2_HOP); n_in += arg; }
    else if (op == 3) { if (arg != ((frames - FV2_T + FV2_ADV) & 0xFFFF)) bad("RELEASE", arg, (frames - FV2_T + FV2_ADV) & 0xFFFF); }
    else if (id < FV2_NCONV) {
        if (arg != (n_in / fv2_cums[id] & 0xFFFF)) bad("RUN", arg, n_in / fv2_cums[id] & 0xFFFF);
        if (id == FV2_NCONV - 1) for (u64 end = n_in / FV2_S; frames < end; frames++) {
            signed char *fr = (signed char *)(u64)FV2_RINGL_BASE + slot * FV2_C;
            for (int c = 0; c < FV2_C; c++) { rnd = rnd * 1664525u + 1013904223u; int v = (signed char)(rnd >> 24); sum[c] += v - fr[c]; fr[c] = v; }
            if (++slot == FV2_T) slot = 0;
        }
    } else if (id == FV2_E_FC2) { if (unit) bad("hidden units", unit, 0); if (++hops == limit) { printf("right hops %llu\n", hops); exit(0); } }
}
static int check_acc(long long acc) {      /* FC1 of one hidden unit, from the true frame sums */
#if FV2_GAP
    const signed char *w = (const signed char *)(u64)FV2_W1 + unit * FV2_C; long long want = ((const int *)(u64)FV2_B1)[unit];
    for (int c = 0; c < FV2_C; c++) want += w[c] * sum[c];
    if (acc != want) bad("accumulator", acc, want);
    if (++unit == FV2_H) unit = 0;
#endif
    return 0;
}
static void load(const char *f, u64 at) { FILE *p = fopen(f, "r"); unsigned w; for (unsigned *m = (unsigned *)at; fscanf(p, "%x", &w) == 1;) *m++ = w; fclose(p); }
int fw_main(void);
int main(int n, char **a) {
    if (mmap((void *)0x10000000, 0x20000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0) == MAP_FAILED || chdir(a[1])) return 2;
    load("dmem.hex", 0x10000000); load("scratch.hex", 0x10010000);
    return fw_main();
}
"""


def host_source(text, change):
    def sub(old, new, flags=0):
        nonlocal text
        text, n = re.subn(old, lambda m: new, text, flags=flags)
        assert n == 1, (old, n)
    cut = r"#if \(FV2_S & \(FV2_S - 1\)\) \|\| \(FV2_T & \(FV2_T - 1\)\)\n.*\n#endif"
    if change == "line":
        sub(r"int n1 = \(int\)\(t / FV2_S\) \+ fo, n0 = n1 - FV2_ADV;", "int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);")
    elif change:
        sub(cut, TRIAL if change == "trial" else "")
    sub(r"SEQ_CMD = \(op << 20\).*?;", "seq_cmd(op, id, arg & 0xFFFFu);")
    sub(r"#define SEQ_CFG\(a\).*", "#define SEQ_CFG(a) dummy")
    sub(r"#define SEQ_STAT\(a\).*", "#define SEQ_STAT(a) 0u")
    sub(r"#define SIO_IN .*", "#define SIO_IN 0u")
    sub(r"#define SIO_OUT .*", "#define SIO_OUT dummy")
    sub(r'__asm__ volatile\("ebreak"\);', "")
    sub(r"int r;\n\s*__asm__ volatile.*?return r;", "return check_acc(acc);", re.S)                     # rqnt8_hw
    sub(r"(?<=static int rq\(long long acc, int M, int sh\) \{).*?\n\}", " return check_acc(acc); }", re.S)
    return HOST + "#define main fw_main\n" + text


def main():
    pick = sys.argv[1].split(",") if len(sys.argv) > 1 else list(CASES)
    text = open(os.path.join(V2, "runtime", "fw2", "fv2_main.c"), encoding="utf-8").read()
    os.makedirs(WORK, exist_ok=True)
    limits = {}
    for case in pick:
        shape, hop, flags, change, _ = CASES[case]
        d = os.path.join(WORK, case)
        os.makedirs(d, exist_ok=True)
        path, window, strides = M[shape] if isinstance(shape, str) else (F9, *shape)
        m = json.load(open(os.path.join(V2, *path.split("/")), encoding="utf-8"))
        for c, s in zip(m["convs"], strides or []):
            c["s"] = s
        m["arch"]["window"] = window
        json.dump(m, open(os.path.join(d, "model.json"), "w"))
        r = subprocess.run([sys.executable, "-B", os.path.join(V2, "tools", "fv2c.py"), os.path.join(d, "model.json"), d, f"--hop={hop}"], capture_output=True, text=True)
        assert r.returncode == 0, (case, r.stdout, r.stderr)
        limits[case] = max(2 ** 32 + 2 * window, 2 * 65536 * window) // hop + 1       # samples: past 2^32, and two periods of (t, fo)
        open(os.path.join(d, "host.c"), "w", encoding="utf-8", newline="\n").write(host_source(text, change))
        open(os.path.join(d, "flags"), "w", newline="\n").write(f"{flags} -DLIMIT={limits[case]}ull")
    sh = ('cd "$1"; one() { gcc -O2 -w $(cat $1/flags) -I$1 -include unistd.h $1/host.c -o /tmp/fw2_long_$1_$$ 2> $1/cc.txt && /tmp/fw2_long_$1_$$ $PWD/$1 > $1/out.txt 2>&1; '
          'rm -f /tmp/fw2_long_$1_$$; }; export -f one; shift; printf "%s\\n" "$@" | xargs -P ' + os.environ.get("JOBS", "14") + " -I{} bash -c 'one {}'\n")
    open(os.path.join(WORK, "run.sh"), "w", newline="\n").write(sh)
    for c in pick:
        if os.path.exists(os.path.join(WORK, c, "out.txt")):
            os.remove(os.path.join(WORK, c, "out.txt"))
    subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", run_soc.wslpath(os.path.join(WORK, "run.sh")), run_soc.wslpath(WORK), *pick], capture_output=True)
    res = {}
    for c in pick:
        p = os.path.join(WORK, c, "out.txt")
        out = open(p).read().strip() if os.path.exists(p) else "no result: " + open(os.path.join(WORK, c, "cc.txt")).read()[:200]
        shape, hop, flags, change, want = CASES[c]
        res[c] = dict(ok=out.startswith(want), result=out, expected=want, hop=hop, flags=flags, change=change, hops_to_run=limits[c])
        print("ok " if res[c]["ok"] else "BAD", c, out, flush=True)
    json.dump(res, open(os.path.join(WORK, "result.json"), "w", newline="\n"), indent=1)
    bad = [c for c, r in res.items() if not r["ok"]]
    print("DONE", len(res), "cases, not as expected:", bad)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
