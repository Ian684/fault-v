# G7 報告：SoC 整合、ABI v1、編譯器與 DSE（2026-12-05）

所有結果只存在本地，沒有推送。決策見 ADR-0022，介面見 `spec/abi_v1.md`，證據在 `evidence/g7/`（含 SHA256SUMS）。證據類別：SIM（功能、cycle）與 SYNTH/ROUTED-OOC（面積、時序），兩者不混用；µs 數字是 OOC fmax 估計，不是實板量測。

## 1. 做了什麼

**2.0 SoC（`rtl/soc/fv2_soc.sv`，模組名仍是 `fault_v_soc`）** = 1.0 SoC 加上：
- 串流序列器 `fv2_seq`（P=1、QD=8、W=16、`CERT_EN=0`），同時是記憶體 master 和 MMIO slave；
- DMEM 與 scratchpad 改用 `fv2_mem_region`，仍是同一組 sky130 SRAM macro；
- MMIO `fv2_seq_mmio` @0x2000_1000、串流 I/O `fv2_stream_io` @0x2000_2000。

1.0 的所有 port、位址和 instance 名稱都保留，所以 1.0 凍結的 testbench 不用改就能跑。

**記憶體共用：**
- 引擎用每個 2 KiB macro 的 port 0 讀 A、port 1 讀 B（1.0 沒用 port 1）；寫入走 port 0，且只在同 bank 沒有 A 讀取時寫。
- 序列器工作時（`eng_owns`），CPU 的資料 port 不 ready，CPU 等待，不會被拒絕。
- `fv2_soc` 在 elaboration 時拒絕 `SEQ_P != 1`：P=4 需要每 cycle 讀四個連續字，但 1.0 的 bank 劃分只給一個 A port（DSE C10 從第一個 hop 就算錯）。

**ABI v1（`spec/abi_v1.md`）：** 記憶體地圖、模型映像格式、MMIO/設定/狀態暫存器、串流 I/O、firmware 協定和相容性規則。

**編譯器 `tools/fv2c.py`：** 輸入匯出的 INT8 JSON，輸出 `fv2_model.h`、`dmem.hex`、`scratch.hex`、`manifest.json`（blob 配置、sha256、預算、檢查）。配置採大者優先。以下情況直接拒絕，不做近似：
- 不支援的圖；s > k；hop 不是 S 的倍數；
- ring 容量 ≥ 2^(W−2)；K > 16；超出容量。

**Firmware `runtime/fw2/`：** 預設 `-DFAST_GAP`；`-DBUSY_TOUCH` 是測試用版本（序列器忙碌時去碰 DMEM 和權重）。

## 2. RAM 規劃（E32）

| 區域 | 內容 | 主要語音 flat | fault9 GAP（FAST_GAP） |
|---|---|---|---|
| IMEM 16 KiB | firmware 程式碼 | 852 B | 1,200 B |
| DMEM 頂端 2 KiB | .data / .bss / stack | 324 / 0 / 剩 1,724 B | 264 / 64 / 剩 1,720 B |
| DMEM 14 KiB + scratch 4 KiB | 權重、偏差、ring、h、logits | 16,976 / 18,432 B | 3,400 B |

Linker script 要求 stack 至少 768 B。Stack 實際最高水位沒有量測。

`verify/soc/test_fv2c.py`：6 個接受案例（每個都有獨立的配置檢查：區域、重疊、firmware 區為空、Theorem R 容量、Lemma W 上界），5 個拒絕案例（超出容量 16 B、s > k、hop 不合、W 太小、K = 18）。**全部 PASS。**

## 3. 驗證（E33、E34）

**1.0 回歸（在最終 2.0 SoC 上）：** 開機、744 次串流執行（兩種模式各 372 次，各含 46 次 reset）、loader 優先權、6,000 筆 arbiter 交易、SRAM bank，全部 PASS；串流 CSV 與 zmmul_p 版本逐位元組相同。

**新測試集（`verify/state/e33_campaign.py`，fv2_seq + engine2 RTL 對照完整重算 oracle）：**
- 定義：case = 一個被檢查的 hop；check = testbench 比對的一個 32-bit 字。
- 14 組全新資料，涵蓋三個凍結模型家族（語音 flat/GAP、fault9 flat/GAP、PU3 flat/GAP），隨機與真實串流，P = 1/4，W = 9/10/16，42 次 epoch、14 次 reset。
- 結果：**12,460 cases、1,670,320 checks、0 不符**（門檻 10k / 1M）。

**端對端 SoC：** 語音 flat、fault9 GAP（預設與 FAST_GAP firmware）以及每個有效的 DSE 組態，每個 hop 都逐位元正確；其中一次用了 301 cycle 的感測器間隔。

**Mutants（E34）：** 10/10 被偵測，未變異的對照組全部 PASS，0 個建置錯誤。

| Mutant | 被誰抓到 |
|---|---|
| g1 引擎在同 bank 的 A 讀取時寫入 | T1、T2 |
| g2 scratchpad 位移差 1 | T1 |
| g3 序列器佔用記憶體時仍允許 CPU 存取 | T1（BUSY_TOUCH） |
| g4 port 1 資料用了 A 的 bank 選擇 | T1、T2 |
| g5 狀態讀取回傳下一個字 | T1、T2 |
| g6 命令寫入在序列器接受前就完成 | T1、T2 |
| g7 輸入載入時從空 FIFO pop | T2（慢速感測器） |
| g8 編譯器漏掉 tap 反轉 | T1、T2 |
| g9 編譯器 ring 少 4 個 frame | T1、T2、T3 |
| g10 編譯器配置忽略區域尾端 | T1、T3 |

T1 = 語音 flat 6 hop + BUSY_TOUCH；T2 = fault9 GAP FAST_GAP 8 hop + 300 cycle 感測器間隔；T3 = `test_fv2c.py`。

**一開始存活的 mutant：** g3、g7 第一次都沒被抓到——firmware 從不在序列器忙碌時碰 DMEM，testbench 也一直讓 FIFO 保持滿。補了 `BUSY_TOUCH` 探針與 `SIN_GAP` 慢速感測器後才抓到。G5/G6 的序列器 mutant 擴充為 11 個並重新對最新 RTL 產生，全部被殺；其中 s9（`cert_noabort`）原本也存活，因為沒有測試檢查 abort 真的發生，現在證書測試集會檢查 hidden buffer 中的 sentinel。

## 4. DSE（E35）

登記表 `evidence/g7/dse_registry.json`（13 個組態）在任何執行前寫好；原始表 `dse_raw.csv` 含失敗組態。xc7z020 OOC P&R，10 ns。

| ID | 變更 | 有效 | LUT | MHz | 語音 hop（cycle / µs） | fault9 hop（cycle / µs） |
|---|---|---|---|---|---|---|
| C01 | 基準 | 是 | 9,745 | 66.4 | 21,412 / 322 | 75,330 / 1,134 |
| **C02** | FAST_GAP firmware | 是 | 9,745 | 66.4 | 21,412 / 322 | 34,567 / 521 |
| C03 | QD=4 | 是 | 9,738 | 64.2 | 21,412 / 334 | 34,588 / 539 |
| C04 | QD=16 | 是 | 9,779 | 62.5 | 21,412 / 343 | 34,567 / 553 |
| C05 | W=10 | 否：語音被拒（ring 280 ≥ 2^8） | 9,866 | 61.7 | — | 34,567 / 560 |
| C06 | W=12 | 是 | 9,456 | 64.5 | 21,412 / 332 | 34,567 / 536 |
| C07 | cert 硬體，pairwise | 是 | 13,032 | 62.3 | 21,412 / 344 | 34,567 / 555 |
| C08 | cert 硬體，class | 是 | 12,268 | 63.9 | 21,412 / 335 | 34,567 / 541 |
| C09 | 核心 v1_zmmul | 是 | 9,850 | 57.3 | 21,412 / 374 | 33,751 / 589 |
| C10 | P=4 | 否：logits 錯誤（單一 A port） | 11,467 | 67.0 | — | — |
| C11 | firmware 區 1 KiB | 否：linker（stack 下限） | — | — | — | — |
| C12 | 1.0 SoC（參考） | 參考 | 5,666 | 56.9 | 無移植 | 276,487 / 4,858 |
| C13 | DMEM_DELAY=2 | 是 | 9,744 | 64.7 | 21,504 / 333 | 35,568 / 550 |

**發現：**
- 13 個登記、9 個有效（門檻 12 / 8）。Pareto（LUT 對語音延遲）：C06、C01/C02。
- 所有 2.0 組態的關鍵路徑相同：CPU 指令暫存器 → 位址解碼 → arbiter → BRAM write enable（18 級），1.0 SoC 也被同一條路徑限制。所以 C01–C08、C13 之間 62–67 MHz 的差異是 placement 雜訊，不是 QD、W 或 DMEM_DELAY 的效果。
- QD、W、cert 硬體都不改 cycle 數；firmware 會：FAST_GAP 讓 fault9 hop 少 2.2×。
- **對 1.0：** C02 每個 fault9 hop 比 1.0 B1 少 **8.0× cycle**，換算時間少 **9.3×**（66 對 57 MHz，OOC 估計）。代價是 +4,079 LUT、+2,532 FF、+5 BRAM、+16 DSP。

**選擇：** 預設 C02。W 維持 16（W=12 省 289 LUT，但 ring 只能 < 1,024 frame，會拒絕語音 hop-2048 掃描）。`CERT_EN` 維持 0（ADR-0021）。

## 5. 判定

| 項目 | 狀態 |
|---|---|
| E32 | **PASS** |
| E33 | **PASS** |
| E34 | **PASS** |
| E35 | **PASS** |

**G7 Gate：PASS WITH DOCUMENTED SHORTFALLS。** 限制：
- 所有 SoC 組態都沒達到 10 ns；瓶頸是 1.0 的 CPU→記憶體路徑，修正（把資料請求暫存一拍）留給 G8。
- µs 數字是 OOC fmax 估計，不是實板量測。
- P=4 需要逐字交錯的記憶體，會破壞 1.0 testbench 的 bank 檢查，沒有做。
- Firmware stack 最高水位沒有量測。
- FPGA 用的 SRAM 替代模型（只用於合成）在同位址 port-0 寫 / port-1 讀時回傳舊值，macro 模型在這種情況下未定義；SoC 不會這樣存取（Invariant I），所有 SoC 模擬都用 macro 模型。
