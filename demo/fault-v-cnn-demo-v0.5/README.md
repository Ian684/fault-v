# Fault-V Edge AI v0.5 — interactive synthetic signal classifier

## Purpose and limitations
A single-page extension of v0.4. Four selectable **fixed synthetic** two-channel 10×2 INT8 signal examples: normal, imbalance, looseness, impact. No sensor is connected. All four use identical fixed Conv1D filters and a trained, quantized Dense layer. This is a synthetic proof-of-concept, not a validated industrial fault diagnostic model. The optional `train_model.py` uses NumPy and a deterministic seed; `model.json` is the exported model, so no NumPy or retraining is necessary to build. On 1,000 held-out synthetic examples generated separately from the 2,800 training samples, quantized accuracy was 948/1,000. The four displayed examples were selected from correct held-out examples; do not present four successful demo runs as independent classification accuracy. The historical 6.16× benchmark belongs to the earlier random_a kernel, not this model or live FPGA timing. No DMA integration or hardware cycle counter yet.

## Changes to hardware and protocol
One new competition image, isolated `cnn_build/`. Reuses Extension B CPU and SoC RTL. In the isolated board wrapper and block design only, AXI GPIO output width becomes 3: bit 0 = run, bits 2:1 = scenario. CPU reads existing GPIO_IN MMIO 0x20000204 to select input; physical SW inputs no longer select the scenario in this competition image. The PS holds case bits stable before releasing run. CPU uses the same model for all cases; UART FVC2 frame includes a case byte read from RAM, 57 numeric outputs, END marker, total 153 bytes. Case ID and all numeric values must match the selected reference across 3 runs. Selecting a new input clears previous results. No fake live PASS, no external network dependency besides Z2 local SSH. Each run uploads a fresh image and reprograms PL (not Flash); do not run v0.4 and v0.5 concurrently against the same board.

## Install and prepare (WSL)
Extract ZIP into `fault-v/demo/2026_competition_v05/` (NOT over the verified v0.4). The complete original repo must exist two directories above.

```bash
cd /mnt/c/Users/PC/Downloads/fault-v/demo/2026_competition_v05
python3 -m venv .venv
source .venv/bin/activate
python -m unittest -v
python prepare.py
```

Expect four PASS machine-code case messages and a final PASS all four machine-code cases. `prepare.py` locally adapts the binary model's GPIO input semantics and verifies the actual generated machine words for all four cases before making the build tree. The source files in history are not modified. If `cnn_build` already exists, rename it before preparing anew. No need to retrain model.

## Native Windows Vivado (PowerShell)

```powershell
cd "C:\Users\PC\Downloads\fault-v\demo\2026_competition_v05"
py -3 build_cnn.py --vivado "C:\Xilinx\Vivado\2022.2\bin\vivado.bat"
```

XSim checks all 4 case selections and their UART frames (612 bytes total), debug, reset and LED. Required marker: `CNN PAYLOAD PASSED: 612 UART BYTES / 4 CASES`. Then build.tcl runs normal Extension B timing/DRC checks and creates bit/hwh, and SHA-256 binds ROM and manifest to the image. Do not use --skip-rtl. If failed, preserve `cnn_build/cnn_sim/tb_cnn.log` or `cnn_build/logs/final_build.log`. No XSim, Vivado or physical hardware available in this development environment, so these acceptance steps are mandatory.

## Live (WSL)
Stop all other demos first. Use existing board network and SSH trusted host key. 

```bash
cd /mnt/c/Users/PC/Downloads/fault-v/demo/2026_competition_v05
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py --live --no-browser --port 8767 --host 192.168.2.99 --user xilinx
```

Input actual SSH and sudo password (not stored). Open http://127.0.0.1:8767, choose a signal, click run. Expect 171/171, 3/3, 153 bytes/round, and the corresponding class name. Run all four scenarios separately and revisit the first to test case switching. Save evidence JSON and original board logs. Only record a backup video after hardware success. Evidence is stored in `evidence/`.

## Local checks performed
12 Python tests pass: protocol framing, wrong case rejection, numeric corruption, metadata, board validation, clearing stale result, and independent integer model inference for all 4 examples. Chromium UI exercised with mock API responses (select, run, clear old result); no JS errors at 1600×900. `preview.png` is an explicitly marked UI mock result, not board evidence. Full machine-code model, RTL and physical acceptance are pending on user's repo and tools. `train_model.py` is optional and rerunning it changes model.json; a changed model requires prepare/build again. v0.4 remains the verified backup.
