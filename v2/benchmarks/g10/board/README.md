# G10 primary-cell board run

This run measures B10, B7 and B6 on the PYNQ-Z2 with the routed K4_50 overlay at 50 MHz. Each configuration uses `kws10_primary_flat`, hop 256 and `speech_test_00` through `speech_test_29` in frozen registry order. Each unit starts with a reset and a fresh boot. Physical runs through this path produce **BOARD_MEASURED** receipts for ADR-0024 §8 and ADR-0030.

The PL captures a core-clock timestamp for each output word. L2 is the cycle interval from the firmware's `0xF3` stamp to the class word. L3 is the interval between consecutive `0xF2` headers in the same unit and can include input-feed stalls. The first L3 for each unit is null. The host reads `OUT_TS` before the `OUT_DATA` pop and uses single 32-bit MMIO stores as in G08 §6. The per-hop FIFO diagnostics summarize the levels sampled while the host drains each frame.

B10 and B7 stamp after copying the hop's input. B6 stamps before EPOCH and before reading the resent window, so its measured L2 includes any wait for the Python/MMIO feeder. B6 also emits one final `0xF3` before blocking on empty input. That stamp is checked in the segment CRC and word count, outside the complete-hop timing records. The verifier marks B6 L2 as host-limited and the paired ratio uses B7 and B10.

## PC commands

Run from the worktree root in PowerShell. Bundle preparation uses the existing `run_soc.py --prepare-only=1` flow, which calls the RISC-V firmware toolchain in WSL Ubuntu-D. It uses the routed K4_50 files in `v2/fpga/g8_board/out/K4_50/` in this worktree or the main checkout. The bundle maker checks the route pass flag, generics and bit/HWH hashes. It prepares two distinct units to check image independence, then shares the images when they match. If they differ it prepares and records per-unit images.

```powershell
$py = 'E:/Codex/Fault_V2_Diamond/venv/Scripts/python.exe'
$tools = 'v2/benchmarks/g10/board'
$bundles = 'E:/Codex/Fault_V2_Diamond/data/derived/board/bundles_g10'
foreach ($cfg in 'B10', 'B7', 'B6') {
    & $py -B "$tools/make_g10_bundle.py" $cfg --build=K4_50
    if ($LASTEXITCODE -ne 0) { throw "Bundle failed for $cfg" }
}
```

For a smoke run, add `--units=N` to build the first N registry units. The destination directory and the manifest copy under `board/bundles/` are created on the first bundle for each tag. Use fresh destinations for new runs and preserve the original bundle with the receipts.

Run the copy/run/fetch wrapper from the owner's PC session. It checks bundle hashes, pins the SSH host key to the project's `known_hosts` and allows interactive SSH and sudo password prompts. The default host and user are `192.168.2.99` and `xilinx`. Each run replaces the loaded PL overlay. The wrapper fetches receipts even when the host reports a segment failure, then returns the host exit code.

```powershell
$results = "$tools/receipts/$(Get-Date -Format yyyyMMdd_HHmmss)"
foreach ($cfg in 'B10', 'B7', 'B6') {
    powershell -ExecutionPolicy Bypass -File "$tools/board_run_g10.ps1" `
        -Bundle "$bundles/${cfg}_K4_50_primary" -OutDir "$results/$cfg"
}
```

Verify the fetched receipts on the PC. Pass the frozen run directory or its `runs/` child to compare L2 by unit and hop. Timing differences are counted separately from frame and oracle exactness. The output JSON holds one analysis-format record per unit under `records`.

```powershell
$sim = 'v2/evidence/runs/g10_frozen_20261210T085408Z_e2cd0de'
foreach ($cfg in 'B10', 'B7', 'B6') {
    & $py -B "$tools/verify_g10_receipts.py" "$bundles/${cfg}_K4_50_primary" `
        "$results/$cfg/receipts.jsonl" "$results/$cfg/verified.json" "--sim-records=$sim"
}
& $py -B "$tools/verify_g10_receipts.py" --pair "$results/B7/verified.json" "$results/B10/verified.json"
```

The pair command reports B7 warm median L2 divided by B10 warm median L2 per unit, then uses the registered paired bootstrap from `analyze.py`. It keeps the 30-unit roster for coverage and reports missing pairs for a smoke run.

To test without a board, replay the saved B10 SIM words and cycle stamps from the `soc.log` referenced by the frozen `speech_test_02` record. The dry run also uses its saved boot images, the routed artifacts and the frozen unit stream.

```powershell
& $py -B "$tools/test_g10_board.py"
```
