# Fault-V Edge AI v1.0｜FPGA 實板驗證正式版

自研 RISC-V AI SoC 的 PYNQ-Z2 實板展示。完整 CNN 在 50 MHz 下，相對 RV32I 加速 5.20 倍，週期減少 80.77%。本附件可追溯 195 輪連續壓力測試、844 次成功效能比較、7,596 次成功推論及 432,972 項數值正確性比對。保留修正前 UART Overrun 的原始紀錄；詳見 RELEASE_NOTES.md。

## 1. 使用已驗證映像（不用 Vivado）

建議解壓縮於原始 Fault-V repository 的 `demo/` 之下。ZIP 已有一層 `fault-v-cnn-demo-v1.0/` 目錄。先停止其他控制 Z2 的程式，接好 Ethernet、確認板端 PYNQ 環境、SSH 及 sudo 權限可用。預設板端 IP 為 192.168.2.99，帳號 xilinx；不同設定用 `--host` / `--user` 指定。

在 WSL 或 Linux 終端機，進入解壓後含 `demo.py` 的目錄：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
```

### SSH 主機身分設定

公開附件的 `cnn_build/known_hosts` 是空白設定範本，不包含原開發板的專用主機公鑰。請從開發板可信的本機終端或管理者提供的資料取得 SSH 主機金鑰指紋，並與連線時顯示的指紋核對。確認正確後，可用 OpenSSH 建立專用信任檔（以下為預設 IP/帳號）：

```bash
ssh -o UserKnownHostsFile="$PWD/cnn_build/known_hosts" -o StrictHostKeyChecking=ask xilinx@192.168.2.99
```

核對指紋後才接受主機金鑰；完成登入後 `exit`。若已有該板可信的專用 known_hosts，可直接複製到上述路徑。不要使用自動接受不明主機金鑰的設定。

### 驗證及啟動

```bash
python demo.py --live --no-browser --port 8770
```

輸入 SSH、sudo 密碼（互動輸入，不寫入程式），開啟 http://127.0.0.1:8770 。不同網路環境可在指令加上 `--host <板端IP> --user <帳號>`。初次安裝依賴可能需要網路，展示時不需要外網。每次執行仍重新載入 Overlay。按 F11 可進入瀏覽器全螢幕。

## 2. 展示操作

選擇四種固定合成雙通道訊號之一，按「執行效能對決」。每次依序執行 RV32I、Custom ISA、DMA + DOT4，各三次，共九次推論；只有所有數值、封包及週期驗收通過才顯示 PASS。分類分數是 INT8 分數，不是機率。盲測按鈕開啟持續模式，之後每次執行抽取不同於上一輪盲測的情境，成功後揭曉。這是展示功能，不是獨立科學盲測，也不是任意感測器輸入。

首次執行上傳硬體映像及接收程式；後續同一服務內可重用已核對的板端檔案。每次均建立新的 Request ID、重新驗證映像及載入 Overlay。失敗時清除舊結果，保留失敗證據，不自動重試。若逾時，重新執行前先確認舊板端程序已停止。同時只允許一套 Demo 控制 Z2。

## 3. 壓力測試及證據

先停止網頁服務，再執行：

```bash
set -o pipefail
python -u demo.py --live --stress-rounds 1 2>&1 | tee stress_new_1.log
# 初步通過後，可自行提高輪數（1 至 10000）
python -u demo.py --live --stress-rounds 10 2>&1 | tee stress_new_10.log
```

每輪四個情境、36 次實板推論、2,052 項數值比對。每個請求在 `evidence/` 保存原始封包、運算週期、執行時間、Request ID、映像雜湊與板端輸出。全部測試完成後產生摘要；失敗回傳非零結束碼。原始附件的測試證據保留不變，含私人網段 IP、板端工作目錄及建置路徑，並非公開伺服器的連線憑證。

## 4. 完整重新建置（選用）

本流程不依賴 v0.7 映像。需要原始 Fault-V repository 的 `history/16_extension_b_int8_apps` 與 `history/17_extension_c_streaming`，以及 Windows Vivado 2022.2。採固定 model.json，不重新訓練。建議另外複製整份目錄進行，不覆蓋正式驗證檔案。

在新工作副本，先備份既有 `cnn_build`，保留舊版硬體映像、身分與證據。`prepare.py` 拒絕覆蓋既有 cnn_build。以下假設備份名稱尚不存在：

```bash
mv cnn_build cnn_build_original
python prepare.py --repo /mnt/c/Users/PC/Downloads/fault-v
```

不要使用 Python `-O`。預期 12 組機器碼功能驗證通過；串流週期由 RTL 驗證取得，功能解譯器不作串流週期預測。

Windows PowerShell 進入同一份工作副本的實際目錄後執行：

```powershell
$env:PYTHONUTF8 = "1"
py -3 build_cnn.py --vivado "C:\Xilinx\Vivado\2022.2\bin\vivado.bat"
```

XSim 驗證 12 組選擇、1,836 UART bytes、硬體週期與 DMA/DOT4 啟動次數。之後執行合成、佈局繞線、Timing、DRC 與 DSP 檢查，產生 bit/hwh 及 SHA-256 身分紀錄。預期標記 `CNN BENCHMARK PASSED: 1836 UART BYTES / 12 SELECTIONS`、`EXTENSION C FPGA BUILD PASSED`。新建置完成後需重新確認 known_hosts 並完成實板驗收。新映像不得直接沿用舊映像的實驗證據宣稱已通過。

## 5. 驗證範圍

發布附件已保存 RTL、ROM、建置報告與實板原始紀錄。文件整理時重跑了硬體來源及映像 SHA-256 核對，並以既有驗收程式重新解碼成功紀錄的 UART 封包。36 項 Python 測試可在本機執行。此次文件及公開封裝整理沒有重新建置 FPGA 或重新操作實板。固定合成訊號不代表真實工業感測器資料；硬體週期不含 SSH、UART、Overlay 初始化。DMA + DOT4 主要加速 Dense 層。不得將 FPGA 測試描述為 ASIC 實際製造、量測功耗或獨立真實資料分類準確率。

## 6. 原始專案

https://github.com/Ian684/fault-v
