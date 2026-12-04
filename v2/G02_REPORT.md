# G2 報告（第一批）：效能計數器、1.0 剖析、記憶體供料（2026-12-03）

所有結果只存在本地，沒有推送。證據路徑：`verify/perf/`、`verify/feed/`、`verify/formal/`、`fpga/fw_v1/build/gap/profile_*`、`fpga/alt1_ooc/`。

## 1. 效能計數器（E12）

`rtl/perf/fv2_perf.sv` 提供兩類 64 位元計數器：
- **互斥 cycle 類別**：硬體會檢查每個 cycle 恰好落在一個類別，不符合時鎖存 `cons_err`。因此只要 `cons_err` 沒被設起，各類別總和必然等於 elapsed。
- **包含式事件**：同一 cycle 可以有多個事件同時計數。

另外具備快照讀取（多筆 32 位元讀取取得同一時刻的值）、同步清除，以及每個計數器各自的 sticky 溢位位元。

單元測試 `tb_perf.sv` 全部通過：
- 手算 10 cycle 的 trace
- 1 萬 cycle 的隨機參考比對
- 守恆檢查的負控制（兩個類別同時成立、或沒有類別成立）
- 清除、`en` 閘控、快照一致性
- 8 位元版本的溢位測試

3 個 mutant 全部被抓到：拿掉溢位旗標、拿掉守恆檢查、讀取改成即時值。

## 2. Fault-V 1.0 剖析：B7-SW，GAP 模型，hop 128

測量範圍是 15 個暖機視窗。硬體計數器守恆成立，PC 直方圖總和也等於 elapsed。

結果：每視窗 276,064 cycle，CPI 7.30。

| CPU 狀態 | 佔比 |
|---|---|
| FETCH（取指令） | **41.1%** |
| DECODE（解碼） | 13.7% |
| LOAD_WAIT 加 LOAD_WB | 12.7% |
| ALU、分支、跳躍 | 17.8% |
| 自訂指令（DOT4ACC／MAC16／RQNT8，全部狀態合計） | **6.1%** |

依原始碼區域統計（用 `-g` 重新編譯，`.text` 與原映像 byte 相同，再用 addr2line 對應）：

| 區域 | 佔比 |
|---|---|
| layer2 | 24.4% |
| 視窗迴圈與 head（含 GAP 總和） | 22.0% |
| layer1 | 21.3% |
| **軟體除法 `__divsi3`／`__modsi3`** | **11.5%** |
| layer0 | 10.2% |
| **`slot()` ring 查找** | **5.9%** |
| 自訂指令包裝 | 4.6% |

由此可得，韌體做狀態管理的成本（ring 索引加軟體除法）約佔 **17%**。此外，B1 韌體每個視窗都把 GAP 總和整個重算，這部分可以改成 rolling sum，是 B1 基準的一項限制。**結論：在 1.0 上，MAC 指令本身只佔約 6% 的時間。**

## 3. 供料：A0、M1、M2（ADR-0015）

| 版本 | 每組 cycle | 使用率 | OOC LUT／FF |
|---|---|---|---|
| A0（1.0） | 7.01 | 14% | 1,015／435 |
| M1（單埠解耦） | 2.01–2.09 | 約 50% | 546／344 |
| **M2（雙埠，選用）** | **1.01–1.02** | **98–99%**（不利情況 66–75%） | 540／311 |

## 4. 形式驗證（ADR-0016）

BMC 找到一個 stale completion 的 bug（HIGH），已修正。修正後的驗證結果：
- 性質 P1–P5 在 M1 和 M2 兩種模式下都通過，深度 30。
- 負控制 mutant 會失敗。

## 5. 狀態與下一步

- E12：PASS（自評，等待獨立審查）。
- E13、E14、E15：PARTIAL。供料間隔與 stall 已實測，M 候選已比較，交易性質也已形式驗證；但 reset、abort、tag wrap 還沒涵蓋，引擎也還沒整合進 SoC。
- E16：NOT_RUN。引擎目前還沒有 descriptor 驗證（範圍、重疊、對齊）；1.0 的加速器有這些檢查。

下一步：
- descriptor 驗證，以及 reset／abort 的處理。
- 在 SoC 層級整合「M2 引擎 + 狀態 ring」。
- 硬體狀態引擎 RTL：tag／epoch、invalidation。

---

# G2 第二批與 Gate 判定（2026-12-04）

詳細內容見 ADR-0017。

## 6. descriptor 驗證與 abort（E15、E16）

引擎在 accept 時鎖存整份 descriptor，之後輸入改變不影響執行中的 job。

| 錯誤類別 | cause |
|---|---|
| G 或 M 不在 1..1024 | 1 LENGTH |
| A、B 或 dst 任一位址超出記憶體（用加寬運算，不會溢位繞回） | 2 RANGE |
| dst 範圍與 A 或 B 的範圍重疊 | 3 OVERLAP |

錯誤的 job 完全不碰記憶體，下一個 cycle 就以 error=1 結束。abort 會立刻停止發出讀取，丟掉已排隊的結果，等固定延遲的讀取管線排空後才結束，不會留下孤兒回應。模擬（ERRCASE、LATCH、ABORT）在 M1 和 M2 都是 0 錯誤。

## 7. 擴充後的形式驗證

harness 在**每個 cycle** 都讓所有 descriptor 欄位、start、abort、讀取資料和 w_ready 任意變化，只假設 G、M ≤ 3，不假設 descriptor 合法。性質 P1–P8 涵蓋：
- 佇列上限與計數器不溢位；
- 寫入停頓時資料穩定；
- 寫出數與發出組數正確；
- 錯誤 job 不碰記憶體（P6）；
- abort 之後不再存取（P7）；
- 每個 accept 恰好對應一個 done（P8）。

過程中的三件事，照實記錄：
1. **z3 跑不動。** 不設記憶體上限時，z3 兩次把整個 WSL 拖垮（使用者核准重啟兩次）。設 8 GB 上限後，兩種模式都在 step 0 回報 out of memory。之後改用 LibreLane 映像中的 SymbiYosys 加 ABC（bit-level），深度 28 只用到 34 MB。
2. **PDR 抓到 harness 的 bug。** 舊的 P8 用 8 位元計數器，跑超過 256 個 job 後會繞回，在第 770 步產生假的反例。這個反例用 yosys sim 重播確認過。P8 已改成 1 位元「job 進行中」旗標，引擎 RTL 沒有改。
3. **無界證明沒有完成。** M2 的 PDR 跑滿 3,000 秒上限仍無結論（沒有反例，也沒有不變式），因此不宣稱無界證明。

| 項目 | 結果 |
|---|---|
| BMC 深度 40，M2 | **PASS** P1–P8 |
| BMC 深度 40，M1 | **PASS** P1–P8 |
| mutant f6（還原 stale completion） | 被抓到（P8a 失敗） |
| mutant f7（錯誤 job 仍發讀取） | 被抓到（P6 失敗） |
| mutant f8（abort 不停止發出） | 被抓到（P7 失敗） |
| PDR（無界） | M2 無結論（INCONCLUSIVE）；M1 在 M2 無結論後手動中止，不算結果 |

## 8. G2 Gate 判定：**PASS WITH DOCUMENTED SHORTFALLS**

- **E12、E14、E16：PASS。**
- **E13：PARTIAL。** 還缺 SoC 層級的 roofline／bytes-per-MAC 文件。
- **E15：PARTIAL。** tag wrap 屬於狀態 ring，要到 G5 才有 RTL；無界證明也還沒完成。

只依賴引擎介面的工作（G3 CPU、G4 MAC／dataflow）可以繼續。驗收標準沒有放寬。
