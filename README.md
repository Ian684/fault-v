# Fault-V：面向邊緣 AI 推論的 RISC-V 自訂指令 SoC

Fault-V 是自己設計的 32 位元 RISC-V 處理器，加上 12 條面向量化神經網路的自訂指令和 INT8 加速器。整個流程只使用開源的 SkyWater SKY130 製程與開源 EDA 工具，從 RTL 做到通過投片前驗證的版圖，並在 PYNQ-Z2 FPGA 上實測。

> 兩個版本都是研究用的投片前設計，沒有實際製造，也沒有經過 foundry 簽核。限制見下方。

| 版本 | 重點 | 入口 |
|---|---|---|
| **2.0**（2026-12） | 串流推論：保留上一次算好的中間結果，新資料進來只算新的部分，輸出和整段重算逐位元相同 | [2.0 介紹](#fault-v-20精確的串流推論)、[最終報告](v2/FINAL_REPORT.md)、[`v2/` 導覽](v2/README.md)、[v2.0.0 下載](https://github.com/Ian684/fault-v/releases/tag/v2.0.0) |
| **1.0**（2026-11） | 從 RV32I 處理器做到版圖：自訂指令、DMA、DOT4 加速器、完整 CNN 推論 | [1.0 介紹](#fault-v-10自訂指令與完整-cnn-推論)、[版圖下載](https://github.com/Ian684/fault-v/releases/tag/v1.0.0)、[FPGA 展示下載](https://github.com/Ian684/fault-v/releases/tag/demo-v1.0) |

# Fault-V 2.0：精確的串流推論

聲音、振動、心電圖這類資料是一段一段進來的。每來一小段就把整個視窗重算一次，大部分計算和上次相同。2.0 用硬體把算過的中間結果留在環狀緩衝裡，每次重用前先檢查它是否還有效，只補算新的部分。

結果必須和整段重算完全一樣，不是近似：所有正式測試的每一個 hop（每次新進的一小段資料）都和獨立程式的整段重算比對過。

## 2.0 架構

![Fault-V 2.0 核心架構](docs/figures/fig_v2_arch.svg)

圖是 H2T 核心，H2C 版圖用的就是它，在 FPGA 上跑 62.5 MHz。較早的核心沒有 M／U 模式和中斷，用在 76.9 MHz 的 FPGA 版本和 H2 版圖。

## 2.0 主要結果

最後一欄是數字的來源。模擬、佈線後分析、板上實測是不同的證據，不能直接互相比較。

| 項目 | 結果 | 來源 |
|---|---|---|
| 和整段重算比週期 | 整段重算是 2.0 的 34.5 倍（語音主測項）、18.69 倍（心電圖主測項） | 模擬 |
| 和標準 RISC-V 核心比週期 | CV32E40P 加 XPULP 是 2.0 的 3.5 倍（10 個軸承測項的幾何平均）、6.364 倍（心電圖主測項）；最接近的測項幾乎一樣快（1.001 倍） | 模擬 |
| 1.0 的 CNN 移到 2.0 | 一次推論從 11,304 降到 852 個週期（少 92.5%），1,004 個輸入的輸出全部相同 | 模擬 |
| FPGA 時脈（PYNQ-Z2） | 76.9 MHz 時序過關，加上 M／U 模式和中斷的核心是 62.5 MHz；1.0 的展示版是 50 MHz | 佈線後 |
| FPGA 正確性 | 274,750 個不同的心電圖視窗，0 個不同 | 板上實測 |
| 長時間執行 | 同一條串流連續 4,296,007,680 個取樣，4,195,320 個 hop 的輸出全對 | 板上實測 |
| 晶片版圖 H2C | 25 MHz、典型角落：時序、DRC、LVS、天線檢查全部通過 | 佈線後 |

![每個 hop 的週期：整段重算是 2.0 的幾倍](docs/figures/fig_v2_speedup.svg)

flat 和 GAP 是兩種模型結尾：攤平後接全連接層，或先做全域平均。hop 越大，能重用的部分越少，倍數就越低。

## 2.0 版圖：接上 Caravel 外框的 H2C

![H2C 版圖](docs/figures/fig_v2_layout.png)

2,920 × 3,520 µm，18 顆 2 KiB SRAM。圖中只顯示 met1–met5 金屬層，不含填充圖形。

- 25 MHz、典型角落、三種導線模型：setup 最差 +10.48 ns、hold 最差 +0.197 ns，DRC、LVS、天線違規都是 0。
- RTL、合成網表、佈線後核心、外框的邏輯等價已用形式方法證明。
- **目前不能送廠：** ChipFoundry 不收 OpenRAM 產生的 SRAM，要先換掉 SRAM，再從合成重做。

細節在 [H2C 資料表](v2/docs/datasheet/H2C_DATASHEET.md)。

## 2.0 沒有成立或沒有達到的目標

四個核心研究假設只有「狀態重複使用」成立。其他結果照實列出：

| 目標 | 實際結果 |
|---|---|
| 提前結束的保證能加速 | 0.98 倍，反而慢一點 |
| 軟硬體共同設計比強的軟體基準快 1.2 倍以上 | 1.096 倍 |
| 同樣資源下電路更好 | 引擎使用率從 14% 升到 89.9%，但邏輯也比較大，沒有優勢 |
| INT8 準確率下降不超過 2 個百分點 | 下降 3.5 個百分點（語音主模型，69.2% 降到 65.7%） |
| FPGA 跑到 100 MHz | 沒過，差 1.588 ns |

每一句話能怎麼說、要一起講什麼條件，以[主張與證據對照](v2/docs/CLAIM_EVIDENCE_MAP.md)為準。

# Fault-V 1.0：自訂指令與完整 CNN 推論

1.0 是一顆 32 位元 RV32I 多週期處理器，加上 12 條面向量化神經網路的自訂指令（INT8／INT4 內積、飽和運算、再量化），並整合 DMA、DOT4 加速器與 18 顆 2 KiB SRAM（共 36 KiB）。整個流程只使用開源的 SkyWater SKY130 製程與開源 EDA 工具，從 RTL 做到通過投片前驗證的版圖。

## FPGA Live Demo

![Fault-V Edge AI Live Demo](docs/figures/demo-v1.0.gif)
自主設計的 RISC-V AI SoC 部署於 PYNQ-Z2 FPGA，
以 50 MHz 執行完整 INT8 CNN 推論。

- 完整 CNN 加速：**5.20×**
- 運算週期減少：**80.77%**
- 成功實板推論：**7,596 次**
- 數值正確性比對：**432,972 項**
- 連續壓力測試：**195 輪**

![FPGA inference results](docs/figures/demo-v1.0-pass.png)
### Demo Videos

- [效能展示](https://github.com/Ian684/fault-v/releases/download/demo-v1.0/01-performance-demo.mp4)
- [隨機測試](https://github.com/Ian684/fault-v/releases/download/demo-v1.0/02-random-test.mp4)
- [FPGA 實板驗證](https://github.com/Ian684/fault-v/releases/download/demo-v1.0/03-fpga-live-verification.MOV)

## 主要結果

| 項目 | 結果 |
|---|---|
| DOT64（64 次 INT8 乘加） | 自訂指令讓執行週期從 21,708 降到 1,022、能量從 28.9 µJ 降到 1.36 µJ（皆約 21.2 倍；比較基準是沒有硬體乘法器的 RV32I） |
| 晶片功耗 | 約 33 mW（25 MHz、TT、mixed 工作負載） |
| 投片前檢查（H0） | KLayout DRC 0、LVS 0、天線 0、三種 RC 的 STA 違規 0、IR／EM 與金屬密度通過 |
| 第二個實體版本（H1） | 縮小 SRAM 間通道，晶片面積 −3.7%，通過與 H0 相同的全部檢查 |

## System Architecture

![System Architecture](docs/figures/fig_arch.png)

## ASIC Physical Design

![ASIC Layout](docs/figures/fig_layout.png)

## Performance and Energy

![DOT64 Benchmark](docs/figures/fig_dot64.png)

![Power Analysis](docs/figures/fig_power.png)

## Development Flow

![Development Flow](docs/figures/fig_flow.png)

# 整個專案

## 資料夾

| 資料夾 | 版本 | 內容 |
|---|---|---|
| `v2/` | 2.0 | 2.0 的 RTL、韌體、編譯器、驗證、FPGA、版圖流程、模型、報告和證據。各子資料夾的說明在 [`v2/README.md`](v2/README.md) |
| `final/design/` | 1.0 | 最終晶片 RTL、測試台、SRAM 模擬模型、合成後網表 `mapped_top.v`、Vivado 測試腳本（`run_xsim.ps1`、`run_regression.ps1`） |
| `final/layout/` | 1.0 | H0／H1 版圖的 OASIS 檔（核心版圖與加 dummy fill 的版圖），以及與 GDSII 的等價檢查結果 |
| `final/results/` | 1.0 | PPA 正式比較、W25 結案報告、H1 結案結果、各項檢查的 JSON |
| `final/scripts/` | 1.0 | 產生上述結果的腳本（W25 結案、H1 簽核與結案、電源 via 修補、交付包建置） |
| `final/macros/` | 1.0 | SRAM 的 LEF、TT Liberty 與模擬模型 |
| `demo/` | 1.0 | FPGA 展示程式，v0.1 到 v1.0 |
| `history/` | 1.0 | 開發過程，依完成順序：Decoder → 控制 FSM → 資料路徑 → CPU 系統 → FPGA → 自訂指令 → 擴充 → ASIC 合成、佈局、繞線 |
| `docs/notion/` | 1.0 | 各階段的設計筆記。2.0 各階段的報告是 `v2/G00_REPORT.md` 到 `v2/G10_REPORT.md` |
| `docs/competition/` | 1.0 | 2026 全國智慧運算與量子資訊創新應用競賽書面報告 |
| `docs/figures/` | 1.0、2.0 | 這一頁的圖，2.0 的檔名以 `fig_v2_` 開頭 |

1.0 的 GDSII、SPEF、DEF 與完整交付包（含 SHA256 清單與自我檢查腳本）檔案太大，放在 GitHub Releases。2.0 的 GDS 和 SPEF 沒有公開，雜湊記錄在 `v2/evidence/`。

## 重現

**2.0**

- **下載**：`git clone -c core.autocrlf=false https://github.com/Ian684/fault-v.git`。不要讓 Windows 轉換換行符號，否則檔案雜湊會對不上。
- **證據稽核**：在 repo 根目錄執行 `python -B -X utf8 v2/scripts/release_check.py audit`，會重算證據檔的雜湊。剛下載的 repo 會列出已知差異（2.0.0 是 52 項），都不是內容不同，原因寫在 [`v2/RUNBOOK.md`](v2/RUNBOOK.md)。
- **模擬和測試**：指令寫在各子資料夾的 README 和報告裡，工具版本在 [`v2/docs/presilicon/TOOLS.md`](v2/docs/presilicon/TOOLS.md) 和 [`v2/STATUS.md`](v2/STATUS.md)。資料集不在 repo 裡，要另外取得。

**1.0**

- **RTL 測試**（Windows、Vivado 2022.2）：在 `final/design/` 執行 `run_xsim.ps1` 與 `run_regression.ps1`（744 次 SoC 整合測試）。
- **閘級測試**：`final/design/scripts/run_gate_linux.sh`，使用固定版本的 LibreLane Docker image。
- **實體設計與檢查**：使用 LibreLane 3.0.16（固定 image digest，見 `final/design/toolchain_identity.json`）、OpenSTA 3.1、sky130A PDK（ciel 版本 `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`）。腳本使用原專案的目錄結構，路徑需依環境調整。

## 限制

**兩個版本都一樣**

- SRAM 只有 TT 1.8 V 25 °C 時序模型。
- 沒有 foundry 簽核，沒有實際製造與晶片量測。

**2.0**

- 能量只有工具估算，沒有用儀器量測。
- 簽核只有 25 MHz、典型角落。H2C 另外做了九個角落的分析，慢角落有 324 個 SRAM 腳位的 slew 超出典型模型的範圍。
- PASS 是專案自己的判定，沒有第三方審查。
- 完整清單在 [`v2/docs/datasheet/LIMITS.md`](v2/docs/datasheet/LIMITS.md)。

**1.0**

- 功耗是不分讀寫的解析模型。
- 時序只做 TT；沒有 fill-aware PEX；IR／EM 只做靜態、平均電流分析。
- 沒有 pad ring、ESD 與 DFT 硬體。

## 授權

本專案自己的程式碼與文件採用 MIT 授權，見 `LICENSE`。

- **1.0 的第三方檔案**（SkyWater SKY130 PDK 衍生的模型、OpenRAM SRAM 巨集）依其原授權，見 `final/design/licenses/`。
- **2.0 的例外**見 [`v2/NOTICE.md`](v2/NOTICE.md)：兩個取自 Caravel 範本的檔案是 Apache-2.0；模型權重依訓練資料的條款，其中 `v2/models/paderborn/` 是 CC BY-NC 4.0，不可商用，`v2/models/cwru_pilot/` 的資料來源沒有明確授權。
