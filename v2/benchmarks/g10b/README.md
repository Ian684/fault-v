# G10b ECG harness (ADR-0037)

The registry is **frozen** since 2026-12-20 (commit 0353f7b, ADR-0037) and the runs are done; the results are in
[G10B_REPORT.md](G10B_REPORT.md). The rest of this file describes the steps as they were planned before the runs.

Two locked inputs changed after the ECG runs: `speech_supplement.py` (4e4cee6, the option `--units`) and the firmware
`v2/runtime/fw2` (ADR-0038). So `frozen()` now stops with "stage-2 inputs changed", as it should; to repeat the scored
runs, check out 0353f7b. `test_seal` in `test_g10b.py` expects the message from before the freeze ("sealed until stage 2"),
so it fails since then. The test file is one of the locked inputs and stays as it is. The other seven tests pass.

Only the following PowerShell commands from the worktree root are for development without EDA.
Use the isolated interpreter for all data access.

```powershell
$py = '../venv/Scripts/python.exe'
$b = 'v2/benchmarks/g10b'
& $py -I "$b/test_g10b.py" -v
& $py -I "$b/make_streams.py" tune
```

The tests use synthetic traces, mocked subprocesses and fold 9. The tune command
prints the contributing ECG IDs and writes 52,224 quantized samples per model.
All paths below for streams, logs, simulator workspaces and records are relative
to `E:/Codex/Fault_V2_Diamond/data/derived/g10b/`. The loader's tune cache
also lives there. No waveform belongs in git.

The registry follows the tune selections in the sibling fault-v checkout's
ADR-0037 (flat seed 1 primary, GAP seed 2 secondary). If absent locally, the
development loader reads those JSON files from that checkout. Stage 2 requires
both files tracked here. Obtain the registered ADR and models before starting
the official gate. Use the same clean checkout and Python environment throughout.

## Future measurement sequence

These are separate operator steps. Stop on any failure. Gate, run and speech
supplement require authorization for the G10 toolchain (WSL Ubuntu-D RISC-V
GCC and Vivado 2022.2 xsim). No timing estimate for this serial ECG workload
is established by G10. Use the recorded wall_s values for planning.

1. Gate builds tune streams and runs 24 cells from reset with EPOCH at hop 100.
   It writes tune/manifest.json, tune/*.npy, gate/meta.json, individual SIM
   records, work files and gate/gate.json. Repeating the command resumes.
   Every cell must match class and logits on 200/200 hops. Capacity rejections
   and timeouts block stage 2. Preserve failed runs by archiving the gate
   directory outside git before a fresh regression.

```powershell
& $py -I "$b/gate.py"
```

2. Freeze checks each record, summary, source identity, model and stream hashes,
   ZIP and SHA256SUMS.txt digests. It writes registry.json and run_order.json
   here. The order shuffles 720 (configuration, model, hop, patient rank)
   tuples with seed 20261209. Ranks 0..29 avoid looking at test metadata.
   Review and commit both files locally before any fold-10 operation.

```powershell
& $py -I "$b/freeze_stage2.py"
git add -- "$b/registry.json" "$b/run_order.json"
git commit -m "Freeze G10b ECG stage 2" -m "Co-Authored-By: Codex (gpt-6.3-astra) <noreply@openai.com>"
```

3. Only after that commit, build test/manifest.json and
   test/<model>/<ecg_id>.npy for the first 30 distinct eligible patients
   ordered by first usable ecg5 record. Board preparation is separate and
   covers **every** fold-10 record including repeats and non-ecg5 labels in
   board/ with the same layout. Neither command contacts a board.

```powershell
& $py -I "$b/make_streams.py" test
& $py -I "$b/make_streams.py" board
```

4. Run in the stored order. This command opts in to LAB11. It records
   frozen/meta.json and frozen/runs/*.json, retaining failures. Repeat the same
   command to resume. Changing streams, source locks or overhead mode prevents
   resume. Every record starts at reset. G10 feeds all complete hops from
   sample zero with causal zero history (156/78/39/19 at 32/64/128/256).
   The roughly 124 full windows at hop 32 in the ADR exclude the initial
   partial histories. Statistics discard exactly three hops as registered.

```powershell
& $py -I "$b/run_frozen.py" --overhead
```

5. Write frozen/summary.json. L2 is F3 to class, including B6 FIFO refills
   after its first chunk (ADR-0025). L0, L3, MACs and budgets remain in the
   records. G10 supplies per-patient warm medians, paired ratio bootstrap
   (2,000 draws, seed 20261203) and tails. A missing or inexact primary pair
   prevents support. R requires median B6/B10 >= 2, J requires B7/B10 >= 1.20.
   Both require lower CI > 1 and >= 5% improvement. A J interval strictly
   straddling 1.20 is indeterminate. Only flat hop 32 decides the rows.

```powershell
& $py -I "$b/analyze.py"
```

## LAB11 and supplementary speech

Without --overhead, runner.worker calls G10 main with its original rtl_files
and JSON writer. test_default_bypass compares raw writer bytes on a synthetic
trace at identical paths. G10b adds its own provenance to the enclosing
cell record in either mode. No G10 or verify/soc source changes are needed.

With --overhead the worker substitutes a private tb_soc copy containing
lab11.svh. Each lab11 hop contains [entry, inclusive engine accept-to-done
cycles] pairs checked against G10 job counts, IMEM/DMEM/scratch byte deltas
from reset or the previous F4 (word reads, strobed writes, both engine read
ports, excluding boot and MMIO), and cumulative stack high-water bytes.
Paint covers aligned __bss_end through stack top exclusive. F4 scans the
last DMEM bank at word precision. Untouched reservations and writes matching
the paint can be invisible. Inspect lab11_error and summary coverage before
reporting. Counters never enter verdicts.

```powershell
& $py -I "$b/speech_supplement.py"
```

This separate 90-cell SIM uses G10's existing derived/test_streams speech
cache, primary flat hop 256, B6/B7/B10 in G10 order. It writes only under
speech_supplement/ marked "supplementary, not frozen".

Open work includes registration, actual SIM and counter validation, freeze,
test timing, separate accuracy evaluation and owner-approved board work.
G10b-X needs the ecosystem board receipt and oracle comparison over at least
100,000 distinct real windows. SIM cannot establish that row. No B0-B5
capacity study or B8/B9 certificate runs are included.

PTB-XL 1.0.3 (CC BY 4.0, DOI 10.13026/kfzx-aw45), Wagner et al.,
Scientific Data 7, 154 (2020), via PhysioNet, Goldberger et al.,
Circulation 101(23) (2000). Derived signals use lead II, 500 Hz and
model-specific INT8 quantization.
