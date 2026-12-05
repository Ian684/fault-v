# G8 報告：FPGA 板級整合、時序收斂與頻率掃描（2026-12-05）

所有結果只存在本地，沒有推送。決策見 ADR-0023，證據在 `evidence/g8/`（含 SHA256SUMS）。

證據類別：
- SIM：功能與 cycle。
- ROUTED：Vivado 實作後時序、DRC、使用率。
- BOARD_MEASURED：2026-12-05 在實體 PYNQ-Z2（192.168.2.99，主機名稱 `pynq`）上取得，見 §5.1。模擬和 dry run 一律不算。

## 1. 做了什麼

**板級邊界（所有候選共用）：**
- 路徑：PS7 → M_AXI_GP0 → AXI interconnect → module reference `fv2_board_payload` → `fv2_board_impl`，位址 0x43C0_0000。
- FCLK0 是唯一的 PL 時脈。
- 按鈕、LED、UART 都是非同步腳位，宣告為 false path。
- 各候選之間只有這一個 cell 的 generic 不同（`V1SOC`、`CPU_REQ_REG`、`CPU_REQ_DEC`、`CAND_ID`）。

**固定的建置身分：**
- xc7z020clg400-1、Vivado 2022.2；PS 設定沿用 1.0 demo 的 `ps_preset.tcl`；XDC `pynq_z2_g8.xdc`。
- 建置腳本：`fpga/g8_board/build.tcl`，由 `queue.sh` 依序執行。
- 每個建置的輸出（`out/<tag>/`，`collect.py` 在建置完成後立即產生）：
  - bit / hwh 及其 sha256；
  - timing、clocks、check_timing、DRC、methodology、route、util、util_hier 報告；
  - `sources.list` + `sources.sha256` + `build.json`。

**AXI-Lite 包裝 `rtl/board/fv2_board_impl.sv`：**
- 永不卡住匯流排：收不下的寫入會丟棄，並設定 sticky 位元。
- 只有 SoC 在 reset 時能經 BOOT_ADDR/DATA 載入，並檢查位址與逾時。
- 輸入 FIFO 512 字；輸出 FIFO 256 ×（cycle 時戳、資料）。
- 硬體收據：每個輸出字的 CRC-32 與計數、已消耗/已推入字數、64-bit cycle 計數、序列器忙碌 cycle。
- 身分暫存器：ID、CAND、PARAMS（所有硬體 generic）。

**暫存器地圖：**

| 偏移 | 名稱 | 偏移 | 名稱 |
|---|---|---|---|
| 0x00 | CTRL [0] run [1] clear | 0x2C | OUT_CRC |
| 0x04 | STAT（halted、boot_busy、FIFO、seq_busy、in/out 溢位、boot_err、run、btn、halt cause） | 0x30 | OUT_COUNT |
| 0x08 / 0x0C | BOOT_ADDR / BOOT_DATA | 0x34 | IN_CONSUMED |
| 0x10 | IN_DATA | 0x38 | PSTAT |
| 0x14 | IN_LEVEL | 0x3C | ID = 0xF2B0_0100 |
| 0x18 | OUT_TS | 0x40 | CAND |
| 0x1C | OUT_DATA（讀即 pop） | 0x44 | PARAMS {CPU_REQ_DEC, SEQ_W[6:0], SEQ_QD, SEQ_P, CPU_REQ_REG, SEQ_CERT, V1SOC, IN_AW, OUT_AW} |
| 0x20 | OUT_LEVEL | 0x48 | BUSY |
| 0x24 / 0x28 | CYC_LO / CYC_HI | 0x4C | IN_PUSHED |

## 2. 時序修正

G7 的結論是：所有組態都卡在 1.0 的 CPU→記憶體路徑。路徑是 CPU ALU 輸出 → 位址解碼 → arbiter → DMEM write enable，共 18 級。實際 P&R 時，C02 在 76.9 MHz 差 −1.020 ns。

兩個新的 `fault_v_soc` 參數，預設都是 0，所以 1.0 testbench 和 G7 的結果都不變：

**`CPU_REQ_REG`：CPU 資料請求的一格暫存 slice。**
- CPU 同時最多只有一個未完成的資料存取，所以一格 slice 就足夠。
- 第一版（K3a）在 76.9 MHz 仍差 −1.038 ns。原因是 region lock 比較（位址與 DMA/加速器工作區間的大小比較，含 carry chain）仍在關鍵路徑上。
- 第二版（K3）在請求進入 slice 時就算好兩個區間成員旗標，每個 cycle 只再套用即時的 busy 位元。
- 這是精確等價：區間邊界只由 CPU 的設定寫入改變，而請求在 slice 裡等待時，CPU 不可能再發出寫入。
- K3 在 76.9 MHz 縮小到 −0.056 ns（2 個端點）。

**`CPU_REQ_DEC`（需搭配 `CPU_REQ_REG`）：CPU 目標解碼也在進入 slice 時算好。**
- 解碼的是 io/seq/sio/dma/acc 命中旗標。
- 這些旗標只是暫存位址的函數，所以同樣精確。
- 拿掉的是 arbiter 前面的 3 級 LUT。
- 結果：K4 在 76.9 MHz **WNS +0.302 ns**。

**代價（SIM）：**
- 每次 CPU 資料存取多 1 cycle。
- fault9 每 hop 多 3.2%（board testbench 35,681 對 34,591）；語音 BUSY_TOUCH 多 4.8%（22,433 對 21,412）。
- K3 與 K4 的 cycle 數完全相同：DEC 只搬動解碼位置，不改握手。

## 3. 驗證（SIM，現行原始碼）

**1.0 回歸**（開機、744 次串流執行、loader 優先權、6,000 筆 arbiter 交易、SRAM bank）：

| 副本 | 參數 | 結果 |
|---|---|---|
| soc2 | 預設 0/0 | 全部 PASS；串流 CSV 與 G7 **逐位元組相同** |
| soc2r | REG=1 | 全部 PASS（cycle 數改變，符合預期） |
| soc2rd | REG=1、DEC=1 | 全部 PASS；串流 CSV 與 soc2r 逐位元組相同 |

**Mutants：**

| Mutant | 被誰抓到 |
|---|---|
| g11 slice 的 lock 旗標固定為 0 | tb_asic_streams mode 0 case 108（halt cause 9，應為 6） |
| g12 目標解碼只在寫入時更新 | tb_asic_boot（C 自我檢查 ROM fault）、tb_asic_streams mode 0 case 105 |

**SoC / board testbench：** 每個 hop 都與完整重算的 oracle 逐位元相同。

| 執行 | testbench | 模型 | 參數 | hop | cycle/hop |
|---|---|---|---|---|---|
| g8b_f9 | board | fault9 GAP（FAST_GAP） | 預設 | 4 | 34,591 |
| g8b_sp | board | 語音 flat | 預設 | 4 | 21,094 |
| g8r_f9 | board | fault9 GAP | REG | 8 | 35,681 |
| g8r_sp | soc | 語音 flat（BUSY_TOUCH） | REG | 4 | 22,433 |
| g8d_f9 | board | fault9 GAP | REG+DEC | 8 | 35,681 |
| g8d_sp | soc | 語音 flat（BUSY_TOUCH） | REG+DEC | 4 | 22,433 |
| g8d_bsp | board | 語音 flat | REG+DEC | 4 | 21,285 |

board testbench 的內容：
- 隨機 AXI master（順序與 stall 都隨機），經暫存器開機；
- 負向測試：開機位址 0x3000_0000 必須設定 boot_err；
- 檢查所有收據（CRC、計數、消耗、sticky、ID、PARAMS）。

## 4. 頻率掃描（ROUTED，E36、E37）

候選：
- **K1** = 1.0 SoC（只建置，作為基準；沒有 2.0 firmware）；
- **K2** = C02；
- **K3** = C02 + REG；
- **K4** = C02 + REG + DEC；
- **K3a** = 第一版 slice，保留作為負面結果。

通過規則：WNS ≥ 0、WHS ≥ 0、TNS = THS = 0、DRC 錯誤 = 0、未約束端點 = 0（只允許宣告的非同步 false path）、每種資源 ≤ 90%。

| 建置 | 實際 MHz | WNS | TNS | WHS | DRC 錯誤 | 未約束 | LUT / FF / BRAM / DSP | 最高使用率 % | 原始碼身分 | 結果 |
|---|---|---|---|---|---|---|---|---|---|---|
| K1_50 | 50.000 | +0.944 | 0.000 | +0.025 | 0 | 0 | 5,785 / 3,207 / 9 / 9 | 10.87 | 現行 | **PASS** |
| K1_75 | 76.923 | -4.639 | -897.026 | +0.050 | 0 | 0 | 5,998 / 3,220 / 9 / 9 | 11.27 | 遺失（見 §6） | FAIL |
| K1_100 | 100.000 | -6.991 | -5101.152 | +0.010 | 0 | 0 | 6,142 / 3,211 / 9 / 9 | 11.55 | 遺失（見 §6） | FAIL |
| K2_50 | 50.000 | +0.718 | 0.000 | +0.015 | 0 | 0 | 10,854 / 5,909 / 14 / 25 | 20.40 | 現行 | **PASS** |
| K2_75 | 76.923 | -1.020 | -47.802 | +0.052 | 0 | 0 | 11,083 / 5,910 / 14 / 25 | 20.83 | 遺失（見 §6） | FAIL |
| K2_100 | 100.000 | -4.728 | -3089.103 | +0.022 | 0 | 0 | 11,361 / 5,925 / 14 / 25 | 21.36 | 遺失（見 §6） | FAIL |
| K3_50 | 50.000 | +1.275 | 0.000 | +0.030 | 0 | 0 | 10,879 / 5,975 / 14 / 25 | 20.45 | 現行 | **PASS** |
| K3_75 | 76.923 | -0.056 | -0.098 | +0.016 | 0 | 0 | 10,928 / 5,976 / 14 / 25 | 20.54 | 遺失（見 §6） | FAIL |
| K3_100 | 100.000 | -2.889 | -1059.584 | +0.043 | 0 | 0 | 11,197 / 6,033 / 14 / 25 | 21.05 | 遺失（見 §6） | FAIL |
| K4_50 | 50.000 | +3.874 | 0.000 | +0.023 | 0 | 0 | 10,706 / 5,981 / 14 / 25 | 20.12 | 現行 | **PASS** |
| K4_75 | 76.923 | +0.302 | 0.000 | +0.036 | 0 | 0 | 10,743 / 5,996 / 14 / 25 | 20.19 | 現行 | **PASS** |
| K4_100 | 100.000 | -1.588 | -261.931 | +0.018 | 0 | 0 | 11,110 / 6,038 / 14 / 25 | 20.88 | 現行 | FAIL |
| K3a_50 | 50.000 | +0.528 | 0.000 | +0.017 | 0 | 0 | 10,870 / 5,976 / 14 / 25 | 20.43 | 遺失（見 §6） | **PASS** |
| K3a_75 | 76.923 | -1.038 | -44.991 | +0.027 | 0 | 0 | 11,110 / 6,019 / 14 / 25 | 20.88 | 遺失（見 §6） | FAIL |
| K1_50_preDEC | 50.000 | +0.944 | 0.000 | +0.025 | 0 | 0 | 5,785 / 3,207 / 9 / 9 | 10.87 | 遺失（見 §6） | **PASS** |
| K2_50_preDEC | 50.000 | +0.718 | 0.000 | +0.015 | 0 | 0 | 10,854 / 5,909 / 14 / 25 | 20.40 | 遺失（見 §6） | **PASS** |
| K3_50_preDEC | 50.000 | +1.275 | 0.000 | +0.030 | 0 | 0 | 10,879 / 5,975 / 14 / 25 | 20.45 | 遺失（見 §6） | **PASS** |

註：
- `_preDEC` 是加入 `CPU_REQ_DEC` 之前的原始碼版本，保留其 source hash 作為歷史；50 MHz 的 K1/K2/K3 已用現行原始碼重建，板上 bundle 只用現行版本。
- 50 MHz 的 slack 不代表 fmax：時序一旦滿足，Vivado 就停止最佳化。
- 非同步例外 = check_timing 列出、且使用者有 false path 的腳位（1 個輸入、4–5 個輸出）。

**結論：**
- **50 MHz：** 所有候選都通過（E37 的基本條件）。
- **75 MHz（實際 76.923 MHz，基本挑戰）：** 只有 K4 通過；K1 −4.639、K2 −1.020、K3 −0.056 ns。
- **100 MHz（進階挑戰）：** 沒有候選通過；K4 最接近，−1.588 ns。
  - 剩下的路徑從包裝的 `run` 暫存器開始：SoC reset 是它的組合函數，再經加速器/arbiter grant → bank 位址 → WEA，10 級、10.85 ns。
  - 下一步的兩刀：（1）在包裝裡把 SoC reset 暫存一拍——這會改變所有候選共用的邊界，整個掃描都要重建；（2）把 1.0 arbiter 的 grant 管線化。
  - 本 gate 不做，記錄為未達成。
- **使用率：** 最高 21.4%（LUT），遠低於 90%。

## 5. 板上流程與實板結果（E36、E38–E40）

**PC 端打包（`verify/board/make_bundle.py`）：**
- 內容：bit、hwh、imem/dmem/scratch 映像、int8 串流、主機程式、job。
- 映像來自與模擬相同的 `run_soc.py --prepare-only`。
- 拒絕沒通過檢查的建置，也拒絕硬體參數與 bitstream generic 不一致的映像。
- manifest 同時寫入 bundle 與 `evidence/g8/bundles/`。

**板上（`verify/board/fv2_host.py`，以 root 執行）：**
- 每段都從 reset + 開機開始，有流量控制地送入串流，再取出輸出。
- 以 JSON 行記錄原始字、硬體收據、fclk0、主機名稱、ID/CAND/PARAMS。
- 遇到 halt、sticky 錯誤或 5 秒無輸出就判失敗。

**PC 端驗證（`verify/board/verify_receipts.py`）：** 不信任板子給的任何結論。
- 用 `reference/oracle.py` 從原始串流重算每個視窗的 logits 與類別，逐字比對。
- 比對主機 CRC、硬體 CRC、計數與消耗收據。
- 比對身分、時脈與候選編號。
- replay 與獨立視窗分開計數。

**自我測試（SIM，不是證據）：**
- `test_verify_receipts.py`：忠實收據 PASS；改一個 logit、改類別、改硬體 CRC、丟一個 hop、錯的 bit 身分、缺 end 紀錄，全部 FAIL。
- `test_host_dryrun.py`：行為模型，乾淨執行 PASS、注入輸出溢位 FAIL、`--repeat=2` 的 replay 計數正確、注入「一次寫入推 5 個字」FAIL。
- 注意：dry run 以行為模型取代 `PL` 類別，所以抓不到 §6 的 MMIO 寫入錯誤；現在改由板上的 MMIO 自我檢查擋下。

**保留測試資料：**
- `data/derived/board/speech_test_12000.npy`（在 repo 外）：G1 測試切分依 ADR-0014 解封，只用於逐位元正確性。
- 12,000 個 hop × 256 樣本，來自 376 段錄音、27 位說話者；按檔案順序播放，不重複。
- 板上比對的是與 oracle 的逐位元一致，不是新的準確率量測。

**Bundle（`E:\Codex\Fault_V2_Diamond\data\derived\board\bundles\`）：**

| Bundle | 建置 | 實際 MHz | bit sha256（前 16） | hop | 段 |
|---|---|---|---|---|---|
| K2_50_speech_test | K2_50 | 50.000 | `cfe7a24654458461` | 12,000 | 6 × 2000 |
| K3_50_speech_test | K3_50 | 50.000 | `ceb87b59eb3e27e1` | 12,000 | 6 × 2000 |
| K4_75_speech_test | K4_75 | 76.923 | `c7637854ee5887e1` | 12,000 | 6 × 2000 |

**執行方式：** 使用者在板上加入一把專用 SSH 金鑰，並暫時允許 `xilinx` 免密碼執行 `sudo /usr/bin/python3`（其他 sudo 仍要密碼，已驗證）。之後由 `board_run.ps1 -Key` 非互動執行；我沒有輸入任何密碼。跑完後應移除這兩項設定（見 §7 後的待辦）。

### 5.1 實板結果（BOARD_MEASURED）

板上時鐘沒有 RTC，收據裡的 `time` 是 2026-09-19，不可信；以下時間一律用 PC 的 UTC 戳記（檔名）。三個 bitstream 依序載入同一塊板。

| 執行（UTC） | Bundle | fclk0 | 視窗 | 獨立 | replay | logit 不符 | 類別不符 | 段 OK | 判定 |
|---|---|---|---|---|---|---|---|---|---|
| 121152Z | K4_75（主機 v1） | 76.923 | 12,000 | 12,000 | 0 | 11,973 | 10,948 | 0/6 | **FAIL**（主機 MMIO 錯誤，§6） |
| 122925Z | K4_75 | 76.923 | 12,000 | 12,000 | 0 | 0 | 0 | 6/6 | **PASS** |
| 124429Z | K2_50 | 50.000 | 12,000 | 12,000 | 0 | 0 | 0 | 6/6 | **PASS** |
| 125917Z | K3_50 | 50.000 | 12,000 | 12,000 | 0 | 0 | 0 | 6/6 | **PASS** |
| 131457Z | K4_75 壓力 30 分鐘 | 76.923 | 1,420,000 | 12,000 | 1,408,000 | 0 | 0 | 710/710 | **PASS** |

- 每段都比對了主機 CRC = 硬體 CRC、硬體輸出計數 = 24,000 字、消耗 = 推入 = 128,000 字、sticky 錯誤為 0，以及 bit/hwh/映像/串流 sha256、PL ID、CAND、時脈。
- 壓力測試：1,801.8 秒、710 段，每段都是 reset → 開機 → 串流，所以也涵蓋 710 次 reset/串流轉換。1,420,000 個視窗中只有 12,000 個是獨立樣本，其餘 1,408,000 個是 replay，分開計數。原始收據 323 MB 放在 repo 外（`data/board_runs/g8_stress/`），repo 內有 sha256 與摘要。
- 「每 hop cycle 中位數」在板上是 K2/K3 約 59,800（50 MHz）、K4 約 91,200（76.9 MHz），兩者都約 1.2 ms/hop。這是 Python 主機逐字餵資料的速度上限，**不是**加速器的運算 cycle（模擬中 K4 為每 hop 22,433 cycle），不能拿來當效能數字。
- 舊 demo（`demo/fault-v-cnn-demo-v1.0`，從 commit 14f0b9d 以 LF 原樣取出）：`demo.py --live --stress-rounds 5`，20/20 PASS，每次約 5.8 秒。只改了登入方式（金鑰），patch 存在 `evidence/g8/board/demo_v10/demo_v10_g8key.patch`；demo 自己的原始碼/映像 sha256 檢查照常通過。

## 6. 工具問題與疏失

- **第一次上板失敗：主機程式的暫存器寫入錯誤（我的錯）。**
  - `fv2_host.py` 用 `struct.pack_into` 寫 `/dev/mem` 的 mmap。在 Zynq 上那是一段 memcpy，一次 4-byte 寫入變成 5 次 AXI 寫入；wrapper 不看 WSTRB，所以每個輸入字被推進 FIFO 5 次（收據：主機送 25,664 字、硬體推入 128,320 字，剛好 5 倍），輸出全錯。
  - 在板上用 `mmio_diag_20261205.py` 直接量到：一次 struct 寫入 → pushed 5；一次 numpy uint32 寫入 → pushed +1。
  - 修正：所有暫存器存取改用 numpy uint32 view（與 pynq.MMIO 相同）；主機開頭加 MMIO 自我檢查（寫一字必須剛好推一字，否則不跑），驗證器缺少或未通過這項檢查就判 FAIL，兩個自我測試都加了對應的注入案例。
  - 重新打包三個 bundle：只有 `fv2_host.py` 的 hash 改變，bit/hwh/映像/串流完全相同。舊 bundle 保留為 `*_host1_struct_mmio`，失敗的收據與摘要保留在 `evidence/g8/board/K4_75_speech_test/`。
  - 為何沒在事前抓到：dry run 用行為模型取代整個 `PL` 類別，模擬只到 AXI 介面，兩者都不經過 Python→/dev/mem 這段。
  - 硬體面的教訓：wrapper 忽略 WSTRB，部分寫入會被當成完整的推入。這不影響本次結果（現在每次都是完整 32 位元寫入），但記在 ADR-0023 的後果中。
- **舊 demo 複本的 CRLF：** 第一次從工作樹複製 demo，git 的 autocrlf 把檔案轉成 CRLF，demo 自己的 sha256 檢查拒絕執行（沒有碰到板子）。改用 `git -c core.autocrlf=false archive` 從 commit 原樣取出後通過。

- **Vivado IP integrator 啟動失敗：** 錯誤是 `Failed to load feature 'ipintegrator'`、xgui `init.tcl`、`Illegal byte sequence`。
  - 都發生在 BD 建置啟動時剛好有 xsim 在跑，或剛砍掉另一個 Vivado。
  - 對策是依序建置，且不在 BD 啟動時跑 xsim；失敗的 log 保留在 `fpga/g8_board/failed_starts/`，該 tag 從頭重建。
  - 本 gate 中我自己又違反一次（17:07 在 K2_50 重建啟動時跑模擬），已重建。
- **保留測試串流一度寫進 repo 內：** 寫成 `fault-v/data/`，未追蹤、未提交，已移到 repo 外並重新打包 bundle。
- **排程檔被就地改寫：** `queue.sh` 讀取時被就地改寫，導致最後幾行沒有執行；已用新的排程檔補跑。
- **11 個舊建置的原始碼 hash 被覆寫：** 我在 17:23 不帶參數執行 `collect.py`，它對每個 tag 用當時的程式樹重算 `sources.sha256`。
  - 受影響的是加入 `CPU_REQ_DEC` 之前的建置：K1_75、K1_100、K2_75、K2_100、K3_75、K3_100、K3a_50、K3a_75 與三個 `_preDEC`。它們的 hash 因此不再代表實際建置用的原始碼。
  - 這些建置的 bit/hwh hash、時序、DRC、使用率報告都是建置當時產生的，沒有受影響；它們也都沒有被打包上板。
  - 已修正 `collect.py`：原始碼清單只在建置後第一次收集時寫入，之後不再覆寫。受影響的 tag 加上 `SOURCES_SHA256_INVALID.txt`，`build.json` 的原始碼 hash 設為 null，被覆寫的檔案保留為 `sources.sha256.recomputed_later`。
  - 所有上板候選（K2_50、K3_50、K4_75）與 K1_50、K4_* 都用現行原始碼建置，hash 有效；K4 建置開始後，沒有任何清單內的原始碼被修改過。
- **一個殘留的 xsim：** 我早先在 scratchpad 做實驗留下的 xsim（14:14 起）一直沒結束，已停止；之後 K2_50 又因 Vivado 讀取安裝檔失敗一次（`invalid argument`，檔案本身可正常讀取），清掉該 tag 的工作目錄後重建成功。

## 7. 判定

| 項目 | 狀態 | 理由 |
|---|---|---|
| E36 | **PASS** | ≥3 個整合候選已繞線且身分對齊（K2_50、K3_50、K4_50、K4_75，加上 K1 基準）；K2_50、K3_50、K4_75 三個在同一塊板上各 12,000 視窗 0 不符 |
| E37 | **PASS** | 50 MHz 時序/DRC/約束全部乾淨、資源 ≤ 21.4%；75/100 MHz 掃描結果完整記錄（75 MHz 由 K4 達成，100 MHz 未達成） |
| E38 | **PASS** | 每個候選 12,000 個保留測試視窗（全部獨立、無 replay），原始收據在 `evidence/g8/board/`；壓力測試的 replay 另外計數 |
| E39 | **PASS** | 30 分鐘（1,801.8 秒）壓力、710 次 reset/串流轉換、1,420,000 視窗 0 不符；舊 v1.0 demo 實板 20/20 PASS |
| E40 | **PASS** | 所有通過的執行類別不符 0、logit 不符 0；PC 端 oracle 獨立重算、CRC/計數/身分檢查；沒有用模擬代替。第一次失敗的執行保留並說明（§6） |

**G8 Gate：PASS WITH DOCUMENTED SHORTFALLS。**
- 100 MHz 進階挑戰未達成（最佳 K4 −1.588 ns）。
- 板上吞吐量受 Python 主機限制（約 1.2 ms/hop），本 gate 不宣稱任何板上效能數字。
- 第一次上板因主機程式錯誤失敗，已修正並保留紀錄。
- 板子沒有 RTC，收據時間以 PC 端為準。

**待辦（使用者）：** 板子上暫時開放的兩項設定，用完應移除：
```powershell
ssh -t xilinx@192.168.2.99 "sudo rm /etc/sudoers.d/fv2 && sed -i '/fv2board/d' ~/.ssh/authorized_keys"
```
