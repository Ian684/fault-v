# Fault-V INT8 Inference Lab v0.4 (competition candidate)

單頁 Demo，先完成基礎版 CHAIN_INT8；尚未加入 DMA 與獨立 DOT4 accelerator 的串接。使用 Extension B 的原有 RTL 與自訂指令，不動原 repository 的歷史資料。固定 random_a 合成資料與權重，不是訓練模型、不是真實感測器、不接受任意輸入。原 v0.1 Extension C Demo 保留在原資料夾，獨立備援。競賽影片另外自行錄製，不在網站內。

## 安裝 (WSL)

把 ZIP 內檔案解壓至 `<fault-v>/demo/competition_cnn/`，與舊的 `competition_2026/` 平行。

```bash
cd /mnt/c/Users/PC/Downloads/fault-v/demo/competition_cnn
python3 -m venv .venv
source .venv/bin/activate
python -m unittest -v
python demo.py --no-browser --port 8766
```

Windows 瀏覽器打開 http://127.0.0.1:8766 。未建置 ROM 時沒有輸入與硬體結果，正常；不應出現 PASS。按 Ctrl+C 停止。

## 產生競賽 ROM

在上面的 WSL 目錄執行 `python prepare.py`，預設讀取 `../../history/16_extension_b_int8_apps/`。必須有完整 repo 原始碼。此步驟重用現有 assembler、reference、binary_model，並對 RAM 結果及 UART bytes 做交叉驗證；只有全部 assert 通過才會寫入隔離的 `cnn_build/`。若失敗請保留輸出，不要跳過 assert。已產生資料夾時不要覆寫原檔，將 `cnn_build` 改名後重跑。再次啟動離線 UI 可見固定輸入及 reference 分數標記，但不會顯示硬體結果。

## Vivado 建置 (需使用者本機執行)

需 Vivado 2022.2、xc7z020 裝置與 XSim 工具。`build_cnn.py` 先執行 UART payload RTL test，再重用 Extension B 的 Vivado build.tcl，最後記錄映像與 ROM、來源及 manifest 的雜湊。不可用 `--skip-rtl` 作為正式 Live 驗收。此步驟未在 ChatGPT 環境跑過。

若 WSL 安裝了原生 Linux Vivado：

```bash
source /opt/Xilinx/Vivado/2022.2/settings64.sh # 依實際路徑修改
python build_cnn.py --vivado "$(command -v vivado)"
```

若只有 Windows Vivado，請在 Windows PowerShell（非 WSL）執行；使用 Windows Python 3，無須另外安裝 Python 套件：

```powershell
cd C:\Users\PC\Downloads\fault-v\demo\competition_cnn
py -3 build_cnn.py --vivado 'C:\Xilinx\Vivado\2022.2\bin\vivado.bat'
```

如果使用 `python` 而非 `py`，改用 `python build_cnn.py ...`。請依安裝路徑修改。不能拿舊 bitstream 更名冒充新版；原歷史 bit/hwh 不會被覆蓋。若建置錯誤提供 `cnn_build/logs/final_build.log` 或 `cnn_build/cnn_sim/tb_cnn.log`。

## Live

回 WSL，確認 Z2 使用原本 SD 卡及 Ethernet，已驗證的 known_hosts 主機金鑰不可跳過。停止原本 UI 後：

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
ssh xilinx@192.168.2.99 # 確認後 exit
python demo.py --live --no-browser --port 8766
```

啟動時輸入 SSH 與 sudo 密碼，不寫入檔案。開啟 Windows 瀏覽器 `http://127.0.0.1:8766`，按「執行推論」。每次會重新部署 PL overlay（不寫 Flash），由 PL 自製 CPU 運算、透過 AXI UARTLite 由 ARM 接收 152 bytes，三輪共 456 bytes。每輪包含 24 個 INT32 conv、24 個 INT8 feature、4 個 INT32 dense、4 個 INT8 logits、1 個 argmax；PC 比對 Python reference，僅三輪全一致顯示 PASS。保留 evidence JSON。UART 每 byte 有 pacing，避免 Linux poll 丟資料；時間包含上傳、reset、UART，不是 benchmark。

## 測試與限制

- 開發環境：8 個 Python 單元測試通過，瀏覽器以受控 fixture 測試 idle、pass、fail；測試資料不包含於 Live 服務。瀏覽器政策阻擋 loopback navigation，改以 set_content 注入測試狀態，不等於實際端到端 HTTP+瀏覽器測試。
- 尚未執行 prepare.py 的原 repo machine-code model、XSim、Vivado 或實體板。必須由使用者依序驗收。原 repo 無法在此環境 git clone，GitHub 寫入權限亦不足。
- 現有 RTL benchmark random_a：71,325 / 11,583 cycles ≈ 6.16×，不含新增 UART reporting，不是實板測量。來源 history/16_extension_b_int8_apps/Verification_Report.md。
- 目前是固定 synthetic CNN fixture，不宣稱模型準確率或實際應用識別能力。未整合 DMA/獨立加速器，待基礎版完成後再做，不應以未完成進階版本參賽。
- 實板驗收：冷啟動一次、重複按三次、斷線恢復、保留真實 evidence；確認後另錄影片。
