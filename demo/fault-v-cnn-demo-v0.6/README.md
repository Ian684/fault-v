# Fault-V Edge AI v0.6 — live FPGA ISA benchmark

## Scope
Retains v0.5's four fixed synthetic dual-channel 10×2 INT8 examples and shared model (fixed Conv1D filters + trained quantized Dense). The dataset is synthetic, not industrial sensor data; held-out synthetic classification accuracy was 948/1,000. The four selected examples are illustrative, not an accuracy study. This version adds actual FPGA cycle measurement; no DMA or independent streaming DOT4 integration. Keep verified v0.4 and v0.5 separately.

## Fair benchmark
One competition-only ROM contains both original Extension B CHAIN_INT8 kernels: pure RV32I (software signed shift/add and software quantization, no M/custom instructions) and Fault-V custom ISA (DOT4ACC, RQNT8). Same input, fixed model weights, output, CPU, memory configuration, and 50 MHz clock. The RV32I baseline is not claimed to be the fastest possible RV32I implementation. A 19-bit hardware counter counts FCLK cycles from the first accepted instruction fetch of the chosen kernel to the first accepted fetch at its end boundary (inclusive start, exclusive end). Includes kernel setup, loads/stores, packing, activation, quantization, argmax and waits; excludes input/weight initialization, PL configuration, UART, SSH, and dashboard overhead. No wall-clock benchmark or ASIC performance claim. 0 and saturated 524287 are invalid counts. Counter result uses AXI GPIO debug bits [31:13]; debug status remains in [12:0]. No changes to the original CPU RTL or history files; isolated SoC/IO instrumentation exposes fetch handshake and a three-bit selection input, with a four-bit PS run/control output in the wrapper and BD.

PS selects case 0..3 and variant 0 (RV32I) / 1 (custom) before releasing reset. FVC3 UART packet includes selector = case + 4*variant, 57 numeric values and end marker (153 bytes). One button executes RV32I/custom alternately three times each, reads hardware counter from actual AXI GPIO, checks the case/mode and every value against independently computed integer reference, and checks each measured cycle count against the independent Extension B cycle formula from the machine-code interpreter. It never substitutes expected counts for physical counts. Any mismatch suppresses the speedup. Expect 342/342, 6/6, 153 bytes/run. Speedup = measured RV32I cycles / measured Custom cycles. µs = measured cycles / actual MHz. Evidence JSON includes raw UART and debug values for six runs. No results displayed until live execution; selecting a new input clears prior evidence from UI.

## 1. Prepare in WSL
Extract to `fault-v/demo/2026_competition_v06/` (not over prior versions). The original repository must be two directories above, including `history/16_extension_b_int8_apps`. Use native Windows Vivado later.

```bash
cd /mnt/c/Users/PC/Downloads/fault-v/demo/2026_competition_v06
python3 -m venv .venv
source .venv/bin/activate
python -m unittest -v
python prepare.py
```

Expect 19 local tests PASS and 8 machine-code selector PASS messages with expected (not measured) cycle counts. `prepare.py` creates isolated `cnn_build` only; if it already exists, rename before retrying. No NumPy required (model.json is exported). `train_model.py` is optional, not needed for this build.

## 2. Native Windows PowerShell: build with RTL acceptance

```powershell
cd "C:\Users\PC\Downloads\fault-v\demo\2026_competition_v06"
py -3 build_cnn.py --vivado "C:\Xilinx\Vivado\2022.2\bin\vivado.bat"
```

XSim checks all eight selector combinations, all 1224 expected UART bytes, reset, LED, debug status and exact hardware cycle count against independent cycle formula. Required success marker: `CNN BENCHMARK PASSED: 1224 UART BYTES / 8 SELECTIONS`. Normal Extension B synthesis, implementation, timing/DRC and image/source SHA-256 follow. Do not pass `--skip-rtl`. If a failure occurs preserve `cnn_build/cnn_sim/tb_cnn.log` or `cnn_build/logs/final_build.log`. Expected final message: `CNN image prepared; physical board verification still required.`

## 3. WSL live run
Close all other Demo servers before programming the same board; do not program the same Z2 concurrently. Existing SSH known_hosts policy retained. No change to SD card or Flash is intended.

```bash
cd /mnt/c/Users/PC/Downloads/fault-v/demo/2026_competition_v06
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py --live --no-browser --port 8768 --host 192.168.2.99 --user xilinx
```

Enter actual SSH password, then sudo password (Enter if identical). Open http://127.0.0.1:8768. Choose each of four cases and run. Check correct class, 342/342, 6/6, positive cycle counts, speedup. Switch back to first input and rerun. Save `evidence/`, bit/hwh, identity/manifest, RTL/build logs and a video outside the interface. No live benchmark claim before these checks. Each click uploads/reloads overlay and runs six tests; the displayed kernel timing excludes this setup time.

## Local validation / pending
19 Python unit tests passed, including mode/case mismatch, corrupt results, bad/zero/saturated counter, count/metadata mismatch, no benchmark on failure, model example predictions, clearing stale data. JavaScript syntax checked; Chromium exercised idle → mock completed benchmark → case switch clearing prior results. Preview is MOCK, not FPGA data. The exact repository source tree and Vivado/PYNQ board are not mounted in this container; full prepare.py against the user's repo, XSim, synthesis, and physical verification remain mandatory. The hardware design is implementation-ready source, not a certified or prebuilt bitstream. Keep v0.4 verified backup until this version passes all checks.
