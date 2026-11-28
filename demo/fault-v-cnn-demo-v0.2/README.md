# Fault-V Demo v0.2

以 v0.1 後端及當時的 v0.2 介面重新封裝；無需重建 Extension C Bitstream。
以下保留原 v0.1 操作說明；頁面數、影片及其他介面功能以本版本實際 HTML 為準。

# Fault-V 2026 決賽 Demo v0.1

將本資料夾內的檔案放到 fault-v/demo/fault-v-cnn-demo-v0.2/。不修改原 RTL，也不需重建 bitstream。Python 3.9+，Windows PowerShell。離線展示只使用 Python 標準函式庫；實板模式需事先安裝 Paramiko。

```powershell
cd <你的 fault-v repository>\demo\fault-v-cnn-demo-v0.2
python -m unittest -v
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1
```

瀏覽器開啟 http://127.0.0.1:8765/。離線模式不能執行實板，不顯示 PASS。按 Ctrl+C 停止服務。

## 實板模式

1. Z2 用原本已驗證的 PYNQ SD 卡開機，連接供電及 Ethernet；使用既有網路設定，預設 192.168.2.99。
2. 事先安裝依賴（會場不需網際網路）：`python -m pip install -r requirements.txt`。
3. `Test-NetConnection 192.168.2.99 -Port 22` 確認連線。
4. `powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -Live`，在終端輸入 SSH 與 sudo 密碼（不寫入檔案）。若不同 IP，使用 `-BoardHost <IP>`，且必須獨立確認 known_hosts 的主機金鑰對應，不可停用驗證。
5. 點擊「載入映像並執行三輪」，會替換目前 PL overlay；不寫 Flash。等待實板結果。重跑同一按鈕即可。
6. 成功預期：50 MHz，三輪 UART `43204f4b0d0a`，0 UART errors，debug 0x1205。每輪是同一固定 ROM 的 137 項內部自檢，不是任意輸入或硬體效能量測。
7. evidence/ 儲存每次結果與 stdout/stderr。板上每次建立獨立目錄，保留供追查，賽後可手動清理。

若 SHA256 mismatch，先檢查 Git checkout 的換行格式或檔案變動，找回原始已驗證套件；不要更改預期雜湊來跳過檢查。若 timeout，先確認板上工作是否已停止，再重新執行。若連線或結果不符，介面顯示 FAIL，不讀歷史紀錄冒充成功。實板未驗證前不要宣稱本 Demo 已通過硬體驗收。

## 展示

AI/DSP 與效能頁呈現已發表的歷史結果，非實板即時效能。ASIC 頁可手動選取真正的 H0/H1 版圖截圖；備用影片頁可選擇本機 MP4。按全螢幕進入展示模式。圖片與影片不會上傳。現場優先事先錄製成功的真實操作影片。

## 驗收

先離線啟動確認五頁，然後實板冷啟動測一次、重跑至少三次；拔 Ethernet 確認 FAIL，重新接線確認可恢復。最後關閉外部網路（保留 Z2 本地 Ethernet）進行彩排。Python 單元測試使用人工測試 fixtures，與實板證據無關。原始資料來源：history/17_extension_c_streaming/Verification_Report.md、history/16_extension_b_int8_apps/README.md、final/results/H0_H1_PPA_Report.md。
