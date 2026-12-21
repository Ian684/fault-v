# G10b ECG on PYNQ-Z2

Use the registered ecg5_flat model (flat s1), hop 32, and a clean checkout
for the entire collection. Each approved run replaces the PL overlay.
Only the owner operates the board. These scripts have no transport code.

## PC setup

Run PowerShell from the worktree root. Keep the session variables for both modes.

```powershell
$py = '../venv/Scripts/python.exe'
$b = 'v2/benchmarks/g10b/board'
$make = "$b/make_g10b_bundle.py"
$check = "$b/verify_g10b_receipts.py"
$build = 'K4_50'
$out = "../data/derived/g10b/receipts/$build"
```

K4_50 runs at 50 MHz. To use K4_75 set `$build = 'K4_75'` before
assigning `$out` (actual routed clock 76.92308 MHz). The maker reads
`v2/fpga/g8_board/out/<build>` here or in the main checkout. It checks
route pass, K4 generics, clock and pinned bit/HWH hashes.

Keep the original `../data/derived/g10b/` tree on the PC. The maker copies
the saved imem, dmem and compiled scratch images from frozen/runs for
unit 9 of the selected configuration. Their SHA-256 values were identical
across all 30 work directories per configuration. No rebuild is needed.
The maker and verifier check the model, registration and selected NPYs
against the frozen inputs. The two manifests and raw_cells.sha256 live in
`v2/evidence/runs/g10b_frozen_20261221T015517Z_2f2a079/`.
Use the same checkout and original bundle for verification.

## Relay procedure for every run

Use the owner's signed ecosystem relay at `http://192.168.2.1:48232`.
With the operator's upload facility copy each bundle to a fresh directory
of the same name under `/tmp/g10b/` on the board. Transfer all nine files
byte for byte, including the Python file.

```text
fv2.bit  fv2.hwh  imem.hex  dmem.hex  scratch.hex
stream.bin  job.json  fv2_host_g10b.py  SHA256SUMS
```

Use the relay's remote command facility in the owner's root Jupyter
environment for the shell commands below. Run one job at a time. Fetch
only **receipts.jsonl** into the matching original PC bundle directory.
Preserve partial receipts on errors and use a fresh board directory for
a retry. Stop on any nonzero exit. The board script checks hashes before
loading the overlay and uses G10's scalar NumPy uint32 MMIO view under
PYNQ Python 3.6. Each ECG gets a reset and fresh boot.

Feed pacing: the host keeps at most (256 - 2) // fw - 1 hops (21 for fw 11) sent but not yet drained, so the
256-word output FIFO cannot overflow. The first board run (2026-12-21) filled the 512-word input FIFO in one go, i.e.
64 ECG hops = 704 output words, and stopped with STAT 0x140 (out_overflow); its receipts are kept by ecosystem
(`E:/Codex/board-archive-20261221-g10b/failed-run1/`). The offline test models an eager output FIFO and checks both
the paced feed and that an unpaced feed raises the overflow bit.

## Paired mode

Build three separate bundles on the PC.

```powershell
foreach ($cfg in 'B10','B7','B6') {
    & $py -I $make paired $cfg "$out/$cfg" --build=$build
    if ($LASTEXITCODE) { throw "Failed to build $cfg" }
}
```

After uploading each bundle, run its command on the board and fetch
the single receipt as above.

```sh
(cd /tmp/g10b/B10 && python3 fv2_host_g10b.py job.json receipts.jsonl)
(cd /tmp/g10b/B7 && python3 fv2_host_g10b.py job.json receipts.jsonl)
(cd /tmp/g10b/B6 && python3 fv2_host_g10b.py job.json receipts.jsonl)
```

Verify on the PC and compute the paired statistics from raw receipts.

```powershell
foreach ($cfg in 'B10','B7','B6') {
    & $py -I $check verify "$out/$cfg.json" "$out/$cfg"
    if ($LASTEXITCODE) { throw "Failed verification for $cfg" }
}
& $py -I $check pair "$out/pair.json" "$out/B7" "$out/B10"
```

The 30 ranks follow test manifest order. All 156 complete hops per ECG
must match the independent oracle, including startup. G10 checks the
frame markers, timestamps, input/output counts, CRC, counters and B6
terminal stamp. For B7 and B10, compare F3-to-class L2 to the hash-checked
SIM JSON per unit and hop. Timing differences are reported separately
from exactness PASS. B6 stamps before input replay and is host-limited.
The pair uses board cycles only, drops three hops per patient, then uses
the median of patient median ratios and a paired 95% bootstrap interval
(2,000 draws, seed 20261203). The decision uses the registered G10b-J rule.

## Scale mode (G10b-X)

Batch indices are zero-based. The default size of 200 yields batches
0 through 10, with 198 records in the last. Build on the PC.

```powershell
$size = 200
$last = [math]::Ceiling(2198 / $size) - 1
foreach ($n in 0..$last) {
    & $py -I $make scale B10 "$out/X$n" --build=$build --batch-size $size --batch $n
    if ($LASTEXITCODE) { throw "Failed to build X$n" }
}
```

For each uploaded batch set n to its index and run on the board.

```sh
n=0
(cd "/tmp/g10b/X$n" && python3 fv2_host_g10b.py job.json receipts.jsonl)
```

After fetching that batch's receipts.jsonl, verify it on the PC with
the same index. The final merge independently verifies every raw file,
so individual verification is optional.

```powershell
$n = 0
& $py -I $check verify "$out/X$n.json" "$out/X$n"
```

After all receipts arrive, merge on the PC.

```powershell
$dirs = @(0..$last | ForEach-Object { "$out/X$_" })
& $py -I $check merge "$out/scale.json" @dirs
```

The merger requires one occurrence of every board manifest ID, a common
build, commit and batch size. Verification stops at the first class or
logit mismatch. Only successful verification writes a report. Scale
uses the reference oracle with overlapping convolution columns cached
within each record. It makes no timing claim. Expected coverage is
2,198 records and 342,888 hops. Distinct full windows count unique
(record ID, end sample) pairs with at least 1,024 samples, giving
125 per record or 274,750 overall. The first 31 padded hops still undergo
exactness checks. The last eight samples do not form a hop.

Each job and receipt header carries BOARD_MEASURED and the input hashes.
Reports retain the job and raw receipt SHA-256. Preserve the original
files alongside the reports. Use new output paths for reruns.

## Offline unittest

```powershell
& $py -I "$b/test_g10b_board.py" -v
```

Uses both local routes, the first frozen B10 soc.log and a synthetic
two-record batch with uncached oracle outputs. Fake MMIO receipts are
temporary test fixtures and must never be submitted as board evidence.

Data credit goes to Wagner et al., PTB-XL, Scientific Data (2020), and
PhysioNet, PTB-XL 1.0.3 (doi:10.13026/kfzx-aw45, CC BY 4.0).
The streams are quantized lead II samples.
