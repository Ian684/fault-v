# Fault-V Edge AI v0.7 — three-mode FPGA benchmark (development candidate)

Independent competition workspace; do not overwrite the verified v0.6. Uses original repository history/16_extension_b_int8_apps for the assembler, golden model and instruction interpreter, and history/17_extension_c_streaming for RTL/board/constraints/build scripts. The new ROM and instrumentation are generated into cnn_build only. Original CPU and accelerator core sources are unchanged; local SoC/IO GPIO width and board wrapper are instrumented.

## Comparison

- RV32I: software integer arithmetic (no M or custom opcodes).
- Custom ISA: original CHAIN_INT8 kernel (100 custom instructions).
- DMA+DOT4: same custom Conv1D/ReLU (72 custom instructions), one six-word DMA from the 24 INT8 feature bytes to scratchpad, four independent six-word DOT4 jobs (one per Dense output), CPU adds bias and uses four RQNT8 instructions, then argmax. 76 total custom instructions. Not an all-layer accelerator, not a batched workload. Four jobs run sequentially; no claim of overlap or speedup.

Same four fixed synthetic examples and same model.json as v0.6. Fixed convolution and trained Dense; synthetic model evaluation, not real industrial diagnostic accuracy. Same Extension C hardware and 50 MHz across modes. Includes setup, DMA copy, MMIO polling, bias and quantization in the kernel measurement. Excludes reset, ROM input initialization, UART, SSH. No board energy measurement. Mode C may be slower than B.

## WSL (from unpacked folder under fault-v/demo)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m unittest -v
python prepare.py
```

The preparation script requires the actual original B/C source directories in the repository. `--repo /path/to/fault-v` overrides the default. It will not overwrite an existing cnn_build directory; rename it before re-preparing. Expected: twelve functional selections pass, 153-byte packets. The interpreter implements atomic DMA/accelerator MMIO only for functional validation, not cycle prediction. A/B expected cycles are from the established instruction/transaction formula; C expected cycles initially zero, filled only after independent RTL measurement. No board PASS from the model.

## Windows PowerShell (same physical folder)

```powershell
$env:PYTHONUTF8 = '1'
py -3 build_cnn.py --vivado 'C:\Xilinx\Vivado\2022.2\bin\vivado.bat'
```

XSim checks twelve selectors, all 1,836 UART bytes, independent start/stop clock-tick difference versus the hardware counter, A/B cycle formula, and engine activity (A/B zero; C one DMA and four accelerator starts). ROM also checks the engine status and progress before use. Expected marker: `CNN BENCHMARK PASSED: 1836 UART BYTES / 12 SELECTIONS`. Build script records measured C reference cycles in manifest, snapshots RTL/build sources, runs synthesis/implementation/timing/DRC, checks 8 DSPs and hashes the produced extension C bit/hwh. Do not use --skip-rtl for competition acceptance.

## WSL live

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py --live --no-browser --port 8769
```

Open http://127.0.0.1:8769. Stop all other board demos first. SSH uses existing trusted host key and passwords entered interactively. Includes v0.6 UART FIFO quiet-window fix (10 ms); rejects short/long packets, UART errors, invalid debug status. Each case runs three rounds of each of three modes (nine executions). The server checks the actual returned bytes, 57 values per execution, and physical cycle counters against reference and each other. PASS requires 513/513 and 9/9 for a case. Across all four cases: 2,052 values, 36 runs. The fastest mode is reported versus RV32I, and DMA+DOT4 versus ISA is separately reported, including if it is slower. See evidence/*.json for logs, exact outputs and cycles. No historical cycles shown as live results. Preview is mocked and clearly labeled.

## Status

23 Python unit tests passed in the development container; browser idle → mock three-mode result → case selection clearing previous result tested. Original repository files are accessible via GitHub for inspection but not mounted in the development container; full prepare.py on the actual source tree, XSim, Vivado and Z2 are pending. This is a candidate, not verified hardware. Keep v0.6 as the competition fallback. If any failure, preserve evidence and logs; do not skip tests or force a PASS.
