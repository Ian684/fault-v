# G3 報告：CPU 架構、Zmmul 與 ISA 驗證（2026-12-04）

所有結果只存在本地，沒有推送。證據路徑：
- `evidence/g3/isa/`
- `evidence/g3/b3/`
- `evidence/g3/regress_zmmul/`
- `fpga/g3_cpu_ooc/`

架構決策見 ADR-0018。

## 1. Zmmul 正確性（E17）

`rtl/v1_zmmul` 是 1.0 RTL 的副本（1.0 原檔沒動），在上面加入 MUL、MULH、MULHSU、MULHU。DIV 和 REM 不支援，執行時一律觸發 ILLEGAL。

參考模型是 `reference/iss_rv32.py`：依 RISC-V 規格**獨立撰寫**，沒有參考 Fault-V RTL。Spike 的建置在這個環境被權限拒絕，沒有繞過，改用這個 ISS。

| 測試 | 結果 |
|---|---|
| 隨機程式差分，Zmmul 核心 | 30 個程式，比對 10,174 條 retire 指令，其中 MUL 類 1,226 條：**0 不符** |
| 隨機程式差分，1.0 核心（不產生 MUL） | 30 個程式，10,177 條：**0 不符** |
| 負控制：MULHSU 符號錯的 mutant | **被抓到**（3/5 個程式不符） |
| 負控制：在 1.0 核心上執行 MUL | **被抓到**（在第一條 MUL 停機 ILLEGAL） |
| 定向測試，9 項（`verify/isa/directed.py`；2026-12-12 更正，原寫 10 項；load-use 序列含在 mul_chain 內） | **全部 PASS**：DIV／DIVU／REM／REMU、FENCE.I、CSR 都觸發 ILLEGAL；MUL 寫 x0；連續相依 MUL；MUL→store→load→MULHU；極端運算元（0x80000000、−1、0x7FFFFFFF） |

每條 retire 指令都逐一比對 (pc, 指令, rd, 寫回值)；最後再比對 DMEM 的 64 個字和停機原因。

## 2. 回歸測試（E19）

1.0 是多週期 FSM 核心，**沒有管線**，所以「hazard」和「flush」在結構上不存在，不另外測。其他項目的涵蓋方式：
- **load-use**：隨機差分中有大量「載入後立即使用」，定向測試 mul_chain 也有。
- **x0、illegal**：見 §1。
- **MMIO、reset、AI 回歸**：在 Zmmul 核心上重跑 1.0 的整套回歸（3 分鐘），全部 PASS。內容包括：
  - UART 開機，以及大小、CRC、逾時、frame error、reset 等錯誤情況
  - loader 錯誤優先序
  - 6,000 筆仲裁交易與 reset cancel
  - SRAM 4 種 bank 模式
  - 744 次串流推論

**744 次串流推論的 cycle CSV 與 1.0 逐位元組相同。** 也就是說，加入 Zmmul 沒有改變任何非 MUL 程式的任何一個 cycle。

## 3. 三種 CPU 比較（E18）

三種核心使用同一份韌體原始碼結構、同一組模型（fault9_v1）與輸入串流，hop 128，16 個視窗；每個視窗的分類都與 oracle 比對，全部 16/16。

| | 1.0（B1，自訂 ISA） | 1.0+Zmmul（B3，純 C） | PicoRV32（B4，RV32IM 純 C） |
|---|---|---|---|
| GAP 串流 cycle／視窗 | **276,487** | 795,194 | 608,113 |
| flat 串流 | **358,877** | 1,185,413 | 927,113 |
| GAP 全重算 | 1,946,377 | 6,702,363 | 5,169,145 |
| flat 全重算 | 2,033,079 | 7,045,130 | 5,412,468 |
| LUT／FF／DSP（OOC） | 2,556／1,559／6 | 2,734／1,559／18 | 1,433／844／4 |
| OOC Fmax（xc7z020） | 約 56 MHz | 約 56 MHz | 約 148 MHz |
| GAP 串流，各自 Fmax 下的時間 | 4.9 ms | 14.1 ms | 4.1 ms |

主要發現（**包含不利的結果**）：
1. 在同一顆核心上，1.0 自訂 DOT4／MAC 指令比 Zmmul 純 C 快 **2.9–3.3 倍**。
2. **如果比較實際時間，PicoRV32 和 1.0 自訂 ISA 核心差不多。** 1.0 在 cycle 數上多出的 2.2–2.6 倍優勢，被 2.6 倍的 Fmax 差距抵消。1.0 的關鍵路徑在 `custom_exec` 單 cycle 的乘加與捨入，不在基本 CPU。
3. 因此，2.0 的主張不能建立在「需要自製 CPU 才能即時」上，而要建立在硬體狀態引擎和供料（G2／G5）上。

**決策（ADR-0018）：** 2.0 主 CPU 用 1.0+Zmmul。理由是競賽作品的延續性，以及回歸測試 cycle 完全相同。G4 必須把 `custom_exec` 拆成管線，或把 MAC16／RQNT8 移到 descriptor 引擎，並重新量測 Fmax。在那之前，任何實際時間的比較都必須用各核心自己的 Fmax，PicoRV32 也要列入比較。

## 4. 形式或等效證據（E20）：PARTIAL

目前的證據是 RTL 與獨立 ISS 的差分（屬於 SIM），沒有 RVFI 或形式證明。

- **支援子集：** RV32I + Zmmul，加上 1.0 自訂指令。沒有 CSR、特權模式、FENCE.I。任何 trap 都會停機，這是刻意的設計，和有特權模式的核心不同，已在 ISS 中寫明。
- **差分的假設：** IMEM 與 DMEM 的記憶體對映與 SoC 相同；程式只產生對齊的存取。未對齊存取的停機原因另由 1.0 回歸測試涵蓋。

## 5. 本批出過的錯（照實記錄）

- **B3 全重算超時。** 第一次跑到 testbench 的 6,000 萬 cycle 上限，B3 全重算算不完。`tb_fw.sv` 改成可以設定上限（預設值不變），重跑時用 2 億。
- **模型檔指錯。** 重跑時一度把 oracle 指到 ADR-0009 修正前的舊 `fault9/` 模型，得到 14/16。查證後發現韌體是用 `fault9_v1` 建的，CPU 本身沒有錯。改用正確模型完整重跑，結果是 16/16。舊目錄留著是為了保留紀錄，但它是個陷阱。

## 6. 狀態

- E17、E18、E19：**PASS**（自評，等待獨立審查）。
- E20：**PARTIAL**。

G3 Gate：**PASS WITH DOCUMENTED SHORTFALLS**，因為 E20 還缺形式證據。

下一步：
- G4：`custom_exec` 管線化或移轉，MAC／dataflow 候選比較。
- G5：狀態 ring 的 RTL，含 tag／epoch／invalidation，並把 E15 的 tag wrap 補上。
