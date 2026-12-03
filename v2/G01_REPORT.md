# G1 報告（第一批）：參考模型、資料、基準（2026-12-03）

**狀態：G1 第一批完成，尚未凍結。** 凍結主資料集、主模型、主 hop 與 test split 需要人類核准，提案見 §6。所有結果只存在本地，沒有推送。證據路徑見 `evidence/g1/`。

## 1. 本批發現並修正的重大 bug（ADR-0009）

匯出器沒有把卷積 kernel 的 tap 順序反轉。oracle 和串流引擎用的是同一套（反向的）索引約定，所以兩者每一次精確性比對都通過；但實際部署的整數模型其實是一個 kernel 時間反向的模型，和訓練出來的模型不同。

- 修正方式：在匯出器中反轉 tap，並新增匯出一致性檢查 `verify/export/check_export.py`，逐層比對 fake-quant torch 和整數引擎的輸出。
- 修正後結果：12 個模型都是每層 ≥99.976% 的元素落在 1 LSB 以內。負控制（故意不反轉 tap）只有 31–78%，會被判為 FAIL。
- 影響：G0 的所有 INT8 準確率數字。這些數字已重測並補註於 ADR-0006 和 ADR-0007。**C2 的 NO_GO 結論不變**；精確性、成本與 RTL 的結論不受影響。

## 2. 參考模型與原生基準

| 項目 | 結果 | 證據 |
|---|---|---|
| 匯出一致性（E08 的一部分） | 12/12 PASS | `evidence/g1/export_check.log` |
| 獨立 C 參考實作（全重算與串流兩條路徑）vs Python oracle（E09） | 12/12 PASS：fault9 每個模型 149 個視窗、語音每個模型 81 個視窗，logits 與類別逐位元一致；`gcc -O2 -Wall -Werror` | `evidence/g1/native_all.log` |
| 交叉編譯大小（rv32i / rv32im，`-O2`） | 計算核心 5.5 / 4.9 KB；模型資料：fault9 flat 10.3 KB、GAP 2.4 KB；語音 flat 10.9 KB、GAP 2.8 KB | 同上 |

修正前留下的 FAIL 紀錄（主機測試的輸入 ring 只有 1,024 格，語音第一個視窗就推入 8,192 點）原檔保留為 `native_all_before_xring_fix.log`。當時 tag 檢查有攔下錯誤，沒有產生錯誤結果。

## 3. 資料（E06）

| 資料集 | 授權 | 分組與切分 | 洩漏檢查 |
|---|---|---|---|
| CWRU 12k DE fault9（36 檔，有 SHA256） | 網站**沒有寫明**授權，不重新散布，**需人類確認** | 以錄音（負載）分組：train 18 筆、tune 9 筆、test 9 筆 | 分組與檔案重疊皆為 0 |
| Speech Commands v0.02 kws10（壓縮檔 SHA256 已記錄） | CC BY 4.0（需標註出處） | 依官方清單（以說話者 hash 分配）：train 2,008 人、tune 245 人、test 239 人 | 說話者重疊 0 |

manifest 位於 `models/manifests/`。test split 目前仍以程式封存，沒有讀取。

## 4. Fault-V 1.0 原版重現（E10、E33）

在 `v2/baseline_repro/design_v1_copy/` 這份副本中執行原版腳本，原版資料夾沒有動：

- `run_xsim.ps1`、`run_regression.ps1`、`run_priority.ps1`：**全部 PASS**（4.1 分鐘）。
- **SoC 串流回歸共 744 次執行（2 種模式 × 372 次）**：每次執行的 CSV（cycles、retired、各類交易數）**和 1.0 的歷史紀錄完全相同**。
- 另外包括：UART 開機、loader 錯誤優先序、6,000 筆仲裁交易，以及 SRAM 4 種 bank 模式。

## 5. 在 1.0 SoC RTL 上實測的韌體基準（新數據）

方法：未修改的 `final/design/rtl` 加上 sky130 SRAM 行為模型，用 xsim 模擬，DMEM delay 1；hop 128、16 個視窗；分類結果與 oracle 比對。B1 指的是 1.0 自訂 ISA（DOT4ACC、MAC16、RQNT8），用 `.insn` 寫成的最佳化核心。

| 模式 | 模型 | 每視窗穩態 cycle | 分類一致 | 備註 |
|---|---|---|---|---|
| **B7-SW-v1**（B1 + 韌體 ring 重用） | fault9 GAP s2 | **276,487** | 16/16 | CPI 約 7.3；每個視窗的 cycle 數緩慢上升（272k → 279k），原因是 RV32I 沒有除法器，ring 取餘數走軟體除法，耗時隨索引的位數增加 |
| B6-v1（B1，每視窗全部重算） | fault9 GAP s2 | 1,946,377 | 16/16 | 重用帶來 **7.04 倍** |
| B7-SW-v1 | fault9 flat s2 | **358,877** | 16/16 | |
| B6-v1 | fault9 flat s2 | 2,033,079 | 16/16 | 重用帶來 **5.67 倍** |
| B0（純 RV32I C，軟體乘法） | fault9 GAP s2 | 6,000 萬 cycle 內**沒算完第一個視窗**（TIMEOUT） | — | 保留這筆紀錄。歷史數據約 339 cycle/MAC，與此一致 |

**成本模型校準**：理論模型估計 1.0 韌體串流每視窗約 8.6 萬 cycle，實測是 27.6 萬，**低估約 3.2 倍**，主要因為 CPU 的控制開銷。ADR-0008 中所有「相對 1.0」的比值因此可能偏保守。G2 會改用實測參數重新校準。

**限制**：16 KiB 的 DMEM 放不下「語音 flat 模型加完整串流」，所以語音的 1.0 基準要等 G2 做出真正的串流輸入 ring，目前標為 BLOCKED。B2（加速器 job）和 B3（硬體乘法）都還沒量：B3 需要有 M 擴充的 core，屬於 G3／B4。

## 6. 凍結提案（**需人類核准**，核准前不解封 test）

| 項目 | 提案 | 理由 |
|---|---|---|
| 主應用與主資料 | **Speech Commands kws10**（說話者切分），hop 128 = **16 ms** | 16 ms 是串流 KWS 的常見更新間隔，符合「hop 由應用延遲需求決定」；test 有 239 位說話者，統計上比 CWRU 的 9 筆錄音可信得多 |
| 次領域 | CWRU fault9 跨負載 | 跨應用領域的泛化檢查 |
| 模型實例（≥3 個，≥2 種拓樸） | kws10 GAP、kws10 flat、fault9 GAP，加上 fault9 flat | 兩種 head 拓樸，橫跨兩個領域 |
| seed | 依 tune 結果各選一個，三個 seed 都報告 | 只用 tune 做選擇 |
| 完整 hop sweep | 32 / 64 / 128 / 256 全部報告 | 不挑選有利的 hop |

**凍結前需要先改善語音模型**：目前逐段準確率只有 52–62%，是 raw waveform 小模型。我建議凍結前只用 tune 資料做一輪模型改善（加寬通道或加深一層，前提是放得進 SRAM 預算），然後才凍結。**若你偏好以 CWRU 為主**，也可以直接凍結；缺點是 test 只有 9 筆錄音，統計力很弱。

## 7. 待辦與阻塞

- G0 遺留：UltraTrail、Giraldo、TCN-CUTIE 的全文（要從 IEEE Xplore 取得）；在 1.0 上量測 ring 管理成本（目前的 B7-SW 實測已含這部分，G2 再用計數器拆開）。
- E07、E08 仍為 PARTIAL：test 尚未凍結與評估；溢位與平手的 golden 還不完整。
- B3、B4、B5 外部 core（Ibex／PicoRV32／CV32E40P）尚未整合；工具鏈已就緒。
- 需要人類確認 CWRU 授權，以及競賽的 AI 使用規則。
