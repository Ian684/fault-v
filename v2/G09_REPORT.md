# G9 報告：H2 ASIC 實作與簽核（2026-12-14 簽核；2026-12-17 閘門結案：PASS WITH DOCUMENTED SHORTFALLS，ADR-0033）

所有結果只存在本地，沒有推送。流程決策見 ADR-0031，閘門判定見 ADR-0033，證據在 `evidence/g9/so2/`（含 `meta.json` 與大型檔的 `large_artifacts.sha256`）。

證據類別：ROUTED（sky130A，LibreLane/OpenROAD/KLayout/Magic/Netgen 簽核流程）。這不是矽晶量測，也不是 ASIC_ESTIMATED。

## 1. 狀態

| 列 | 狀態 | 說明 |
|---|---|---|
| E41 | PASS | 工具、PDK、SRAM、SDC 身分與 H1 相同；記憶體容量相同（18 顆、36 KiB）；25 MHz 基準兩邊都過。「容量」指記憶體容量（擁有者 2026-12-17 決定） |
| E42 | **PASS** | 25 MHz TT 3-RC STA 乾淨、例外合法、DRC/LVS/antenna 乾淨（so2） |
| E43 | **PASS** | density/fill/connectivity/static IR/負控制都過；平均 EM 最差只到上限的 20%（2026-12-17，§2） |
| E44 | PASS | H1、H2 用同一方法（只縮 SRAM 間隔，同一映像，取全域繞線零溢出中最小的）各試 4 種：H1 溢出 6047/7637/1914/0，H2 15263/1456/595/0 |
| E45 | PASS | SRAM/邏輯拆分、activity 敏感度、40/50 MHz 掃描，加上 C08 工作負載的閘級模擬 activity（§2b） |

G9 閘門還沒完成；H2 簽核本身（so2）是 **SIGNOFF_VERDICT PASS**。

## 2. so2 結果（實作 p860x590k5r）

- 晶粒 2,644 × 3,607 µm；core 面積 8.545 mm²；18 顆 `sky130_sram_2kbyte_1rw1r_32x512_8`（5.12 mm²）。
- 標準單元 122,470 顆（面積 0.888 mm²），填充 194,777、antenna diode 3,940；總 instance 使用率 0.703。
- 3-RC STA（TT 025C 1v80，40 ns）：

| corner | setup WS | hold WS | 違規（setup/hold/slew/cap/fanout） |
|---|---|---|---|
| nom | +8.689 ns | +0.146 ns | 0 |
| min | +9.113 ns | +0.157 ns | 0 |
| max | +8.399 ns | +0.137 ns | 0 |

- KLayout DRC 0；antenna 0；LVS 0 錯誤，負控制 43 錯誤（依規定必須失敗）；static IR 最差 0.585 mV。
- Sliding density（700 µm 視窗、70 µm 步距）：FOM、POLY、LI、MET1–MET5 全部 0 個失敗視窗，門檻沒有改。
- FOM geometry 24/24 tile、dummy grid 篩選通過；BEOL fill DRC 0 項 / 155 類。
- 平均 EM（2026-12-17，`asic/h2/signoff/em/`）：psm 算出 VPWR/VGND 每段電流，用 tech LEF 的 DCCURRENTDENSITY AVERAGE 檢查，
  而且假設每層都是最窄的電源線、每個 via 只有 1 個 cut（最壞情況）。最緊的是 met1→met2 via：0.058 mA / 0.29 mA = 20%；
  met4 0.35 mA / 20.4 mA = 1.7%；via4 0.32 mA / 2.49 mA = 12.9%。檢查程式的負對照（超過上限）會判失敗。
- 功耗（STA 預設 activity，只供參考，E45 才是正式量）：總計 41.1 mW。

## 2b. E45 功耗與頻率（2026-12-17，`asic/h2/signoff/power/`，so2 版圖與 SPEF，TT）

- 預設 activity、25 MHz：總計 40.6 mW；SRAM 25.2 mW（62%，18 顆 × 1.40 mW）、時脈 8.2 mW（20%）、暫存器 7.2 mW（18%）、組合邏輯約 0。
  組合邏輯約 0 表示預設 activity 幾乎沒有資料切換，這個數字偏低，只能當下限參考。
- 敏感度（全域 activity 0.05 / 0.1 / 0.2 / 0.3 / 0.5）：46.6 / 52.7 / 64.8 / 76.8 / 101.0 mW。
- 頻率掃描（只改時脈週期，nom/min/max RC）：

| 頻率 | setup WS nom / min / max | 結果 |
|---|---|---|
| 25 MHz | +8.69 / +9.11 / +8.40 ns | 過 |
| 40 MHz | +1.19 / +1.61 / +0.90 ns | **過**（hold 不變） |
| 50 MHz | −1.31 / −0.89 / −2.11 ns（max TNS −252 ns） | **沒過** |

  關鍵路徑是半週期路徑，所以週期每少 1 ns，slack 只少約 0.5 ns。
- **工作負載 activity（2026-12-17）**：Codex 在最終 so2 netlist 上做功能閘級模擬（xsim，沒有 SDF），跑 C08 語音兩個 hop，
  24 個輸出字和 RTL 跑的 soc.log 完全一樣（我另外對過），時間固定差 20 個開機週期。SAIF 對到 275,773 個 pin，
  沒對到的 878 個都是沒接線的 pin。`evidence/runs/e45_gls_20261217T051211Z_d26f35/`，腳本 `asic/h2/signoff/power/gls/`。

| 25 MHz，TT | 總計 | SRAM | 時脈 | 暫存器 | 組合邏輯 |
|---|---|---|---|---|---|
| 一個 hop 運算中（837.5 µs），nom RC | 42.18 mW | 25.17 | 8.17 | 7.31 | 1.52 |
| 等待輸入（40 µs），nom RC | 40.59 mW | 25.17 | 8.17 | 7.24 | 0 |
| 運算中，RC min / max | 41.82 / 42.52 mW | | | | |

  每個 hop 約 35.3 µJ。用運算中的 activity 重跑 IR/EM：IR 最差 0.612 mV（原 0.586），EM 最緊 20.2%（原 20.0%），通過。
- 限制：SRAM 的 OpenRAM liberty 對選取/未選取、讀/寫給的時脈能量一樣，所以佔 60% 的 SRAM 功耗不隨工作量變；只量了開機後一個 hop；
  零延遲模擬沒有 glitch；wrapper 沒有串流腳位，testbench 在 SIO 讀取時直接送感測資料；40 MHz 沒有重新模擬 activity。

## 3. 身分與雜湊（sha256）

| 檔案 | sha256 |
|---|---|
| GDS `final/gds/fault_v_asic_top.gds` | `78b6d0f9feecbf6ccdbee3b3f6b5f78266483e7045bd7c53c0908c1a331f38db` |
| netlist `final/nl/fault_v_asic_top.nl.v` | `da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c` |
| power netlist `final/pnl/fault_v_asic_top.pnl.v` | `e14330306c03f15636bc53fdd5822a855397378d4139336796604554ea865788` |
| 含 fill 的 GDS `fill/final_fill/filled.gds.gz` | `a0f40f998da7a8d53e6f87967cd2e5c7137beb33818ce06973a13eb7422cb6c6` |
| 輸入 odb（rc5 繞線） | `c90fab77e7130d6c18628de875a023bcde9a53fa37f560fcc0d8be7889ef1afb` |

其餘（DEF、ODB、三個 SPEF、BEOL rdb）見 `evidence/g9/so2/large_artifacts.sha256`。大型檔留在 WSL `~/fv2_asic/ppa/h2/p860x590k5r/signoff/so2`。

## 4. 怎麼走到 so2

1. 完整繞線後有 short 與 417 個 antenna net：ECO 回合 r1–r5 清掉指定 net、重繞到 DRC 0，再用只插 diode 的 ant2–ant4 到 antenna 0。
2. so1（2026-12-13）FAIL：hold 57、slew 3,040、cap 278、FOM density 185 個視窗。
3. FOM：標準單元列裡的 NSDM/PSDM 擋住 FOM dummy fill，改在 FillInsertion 先放 decap cell，FOM 185 → 0、LI 1 → 0。
   （先前把 FOM 當成 macro 固有限制申請例外的提議，前提錯誤：fill 其實會放進 macro 範圍內。這個提議在提交前已撤回。）
4. 時序：RC 回合 rc1（大量 resize、hold dlygate）→ rc2 → rc3（只重繞時脈 net，變差，保留為失敗紀錄）→ rc4 從 rc2 重來
   （時脈 net 一分為二、buf_4 繞路 net 改 upsize）→ rc5（一個 resize）全部乾淨。
5. so2 從 rc5 重新跑完整簽核鏈，結果 PASS。

## 5. 限制

- G9 簽核只用 TT。多 corner 分析（PRESILICON P3，2026-12-17）：SS 100°C 1.60 V 在 25 MHz setup −2.00 ns，45 ns（22.2 MHz）+0.50 ns，
  但 slew/cap 違規上萬（電氣限制，降頻也不會消失）；FF −40°C 1.95 V hold 只剩 +0.0018 ns；SRAM 只有 TT liberty。多 corner 的修正放在要下線的 H2T 上做。
- OpenROAD 內建 STA 在 TT RC max 另外看到 8 個 pin 超過 max cap ≤0.0009 pF（上限 0.13 pF），簽核用的 OpenSTA 3.1 判過；已記錄，下一次實體迭代一起修。
- EM 和 IR 原本用 STA 預設切換率；E45 工作負載功耗高了約 4%，已用運算中的 SAIF 重跑，仍通過（§2b）。
- SRAM 用廠商特性化 liberty；完整 macro 的 ngspice 在這台機器上跑不完（PRESILICON §1b）。
- 這是簽核流程結果，不是矽晶；任何速度或功耗數字都不能當成量測值。
