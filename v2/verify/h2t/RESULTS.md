# H2T-0 simulation results

Windows xsim 2022.2 (build 3671981), 2026-12-17. SIM only. The final runs
used clean commit `23a159b`, including H2T RTL `4ced0b6`. H2 inputs are
unchanged from `ee7217f`. Run from the worktree root in PowerShell.

```powershell
../venv/Scripts/python.exe -B v2/verify/h2t/run.py directed
../venv/Scripts/python.exe -B v2/verify/h2t/run.py soc
../venv/Scripts/python.exe -B v2/verify/h2t/run.py cert
```

Use the project venv with NumPy, Vivado at `D:\Xilinx\Vivado\2022.2\bin`
and WSL Ubuntu-D with the fw2 toolchain. In the original sparse checkout,
also materialize these tracked inputs before running.

```powershell
git sparse-checkout add '/v2/verify/h2t/' '/v2/reference/' '/final/design/macros/model.v' '/v2/models/speech_pilot/kws10_c/model_flat_s1.json' '/v2/benchmarks/g10/run_g10.py' '/v2/benchmarks/g10/fv2c_cert1.py'
```

## Negative control

The same bench drives the SoC CPU data bus in both builds. Only the three
source substitutions in [the file list](../../rtl/h2t/README.md) change.
Each row uses the same check on H2 and H2T. A timeout, tool error or missed
fallback edge cannot count as a negative control.

| Review | Directed check | H2 | H2T |
|---|---|---|---|
| #4 | Cancel in fallback S_DENSE, status +0x80C and completed jobs | FAIL 0x00100041, 2 | PASS 0x00100011, 1 |
| #5 | Busy config returns error, idle retry sets base to 99 | FAIL error=0, base stayed 0 | PASS error=1, retry accepted |
| #6 | FC2 LENGTH error, EPOCH, independent DENSE_BUF, status +0x80C | FAIL 0x00100041 | PASS 0x00100000 |
| #7 | EPOCH write at 5120 rejected, bus_err and recovery | FAIL write accepted, no error | PASS no handshake, ENGINE/RANGE |
| #8 | Dirty all eight entries, reset all fields, write only f0 | FAIL groups=0x7ff | PASS groups=0 |
| #10 | Non-CERT +0x408 and +0x40C reject without side effects | FAIL latch=0x1234, data error=0 | PASS latch=0, data error=1 |

H2 passed 0/6 and failed 6/6. H2T passed 6/6 and failed 0/6. Case #7
also checks word 5119, the 8192 alias on fill and dense weights, sticky
flags, independent W1C, set over simultaneous clear for each flag, reset,
INPUT, RELEASE and a no-work RUN. Cases #4 and #6 program the actual CERT
tables, run FC1 in full mode and reach the FC2 fallback.

## Paired SoC regressions

Both use `v2/models/speech_pilot/kws10_c/model_flat_s1.json`,
`../data/derived/speech_tune_stream.npy`, hop 256, 12 hops, P=1 and the
macro SRAM model. Each target has a fresh xsim snapshot.

- **C08 speech** is the single `e35_dse.py` speech case with SEQ_CERT=1,
  SEQ_CSCHEME=1 and ALWAYS_FULL firmware. It exercises CONV and DENSE.
  The runner calls the unchanged `run_soc.main()` with its original
  `tb_soc.sv`, compiler, firmware, oracle and verdict.
- **B9** exercises CERT jobs from firmware. C08 alone only builds
  the hardware. The existing `benchmarks/g10/run_g10.py` B9 path uses
  `run_soc.py --prepare-only=1`, the same RTL list provider and testbench,
  and its own stamped-output oracle checks. All 12 hops certified on each
  build. The oracle checked the class, certificate bit and ten sentinel
  words per hop. C08 checked all ten logits and the class per hop.

| Case | H2 | H2T | Matching OUT words with cycles | Total cycles | Busy cycles | Retired |
|---|---|---|---:|---:|---:|---:|
| C08 speech | PASS 12/12 | PASS 12/12 | 144/144 | 258532 | 175283 | 37588 |
| B9 | OK 12/12 | OK 12/12 | 204/204 | 668298 | 184859 | 96442 |

Each counter is identical across the pair. C08 steady median was 21412
cycles/hop. B9 also matched 12/12 MACS records. Combined per build,
24/24 hops passed, with 348/348 matching output words and no halt,
timeout or sequencer error.

Local receipts under `v2/evidence/runs/` include `meta.json` with commands,
commit, dirty state and input hashes. The directories are ignored by Git.

| Mode | Run directory | Evidence |
|---|---|---|
| directed | h2t0_20261217T004649Z_d0597b | h2 and h2t xsim.txt |
| soc | h2t0_20261217T004648Z_c7ded4 | work_h2 and work_h2t result.json and soc.log |
| cert | h2t0_20261217T004649Z_e54d24 | h2 and h2t JSON and logs |
