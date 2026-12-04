# G5 報告：硬體串流狀態引擎（2026-12-04）

所有結果只存在本地，沒有推送。決策見 ADR-0020，定理與證明見 `spec/theorem_R.md`，證據在 `evidence/g5/`（含 SHA256SUMS）。

## 1. 做了什麼

`rtl/state/fv2_seq.sv` 把串流狀態放進硬體，內含：
- ring 表：每個 ring 的 base、容量、frame 大小、hi、slot_hi、rd_lo；
- layer 表；
- 索引檢查模組 `fv2_ring_chk`；
- G4 的 `fv2_dot_engine2` 引擎。

CPU 只需下四種命令：EPOCH、INPUT、RUN、RELEASE。主模型每個 hop 只要 **6 條命令**，原本要 43 個 descriptor。

這個設計**不用每個 slot 的 tag RAM**，改用三個機制保證讀到的一定是對的資料：

1. **不變式 I：** 寫入一定依序進行，所以容量 C 的 ring 永遠正好存放 frame [hi−C+1, hi]。
2. **EPOCH 全部清零：** 清零後，slot 裡就是 frame −C…−1，值都是 0，剛好等於合約規定的負索引補零。冷啟動因此不需要特例。
3. **讀寫檢查：** 讀取前檢查視窗是否還在 ring 內（STALE），寫入前檢查是否會蓋掉還沒釋放的 frame（OVERWRITE）。

引擎的 B 埠加了 ring 模式。跨過 ring 尾端的視窗仍會依索引順序讀出。

## 2. 定理（E24）

`spec/theorem_R.md` 寫出六部分：
- 支援的圖合約；
- Theorem R 的完整證明（base、induction、boundary）；
- 硬體實現的不變式 I；
- Lemma W：有限位元索引的 wrap，即 E15 的 tag wrap；
- 容量公式 C_l = new_l + k_{l+1} − s_{l+1}；
- epoch、reset、錯誤的語意。

**Lemma W 已在 RTL 模組上形式化證明。** 對 W = 6 和 W = 8，範圍內所有輸入組合都窮舉檢查過，並與寬整數定義比對。兩個 mutant（拿掉 slot 回繞修正、改成無號比較）都會失敗。

## 3. 全串流驗證（E25、E26）

**比對方式：** 每個 hop 都把 T 個最後一層 frame（flat 模型再加 hidden 和 logits），與**完整重算、不做任何重用**的 `Oracle.window` 逐位元比對。錯誤原因則與 `Mirror` 比對；Mirror 是用無界整數實作的 ring 規則參考模型。

| 組 | 模型與 hop | P | W | 檢查數 | 結果 |
|---|---|---|---|---|---|
| sp_p1、sp_p4 | speech flat，256 | 1、4 | 10 | 各 7,242 | PASS |
| f9_p1、f9_p4 | fault9 GAP，128 | 1、4 | 10 | 各 6,272 | PASS |
| f9_p1_w9 | fault9，128 | 1 | 9 | 5,504 | PASS |
| f9_p1_w16 | fault9，128 | 1 | 16 | 3,456 | PASS |

**合計 35,988 項檢查、270 個 hop，0 不符。**

每組涵蓋的情境：
- 冷啟動（負索引補零）；
- 串流中途 EPOCH（換一段新資料，從索引 0 重新開始）；
- 硬體 reset 後重新設定；
- 錯誤情境：STALE、兩種 OVERWRITE、ALIGN、ENGINE、BADCMD、sticky 錯誤、容量少一格的 ring；
- 錯誤後用 EPOCH 恢復。

**索引 wrap：**
- W = 9 時，輸入索引每 512 個樣本就 wrap 一次；
- W = 10 時，每 1,024 個樣本 wrap 一次；
- 預設 W = 16 時，8 kHz 下約每 8 秒 wrap 一次。所以 wrap 在實際使用中是常態，不是邊角情況。

## 4. 形式驗證與負控制

- **ring 索引運算：** Lemma W 已證明（見 §2）。
- **engine2 有界證明：** P1–P9，深度 36，P = 1 與 P = 4 都做。harness 每個 cycle 都讓所有 descriptor 欄位、start、abort、資料和 backpressure 任意變化。P9 是新增的「ring 模式下 B 讀取不出界」。結果：**兩者皆 PASS**（P=1 用 196 秒，P=4 用 438 秒）。兩個負控制都失敗，重播確認失敗的正是目標性質：拿掉 ring 回繞的 mutant 觸發 P9，錯誤 job 仍發讀取的 mutant 觸發 P6。
- **模擬 mutant：** 全部從最終 RTL 產生。
  - 序列器 8 個：**全部抓到**。其中兩個只有特定情境抓得到：拿掉 OVERWRITE 檢查只有 speech 的容量不足 ring 抓得到；32 位元結束比較只有 speech 和 W = 9 抓得到。
  - 引擎 7 個：**全部抓到**。其中拿掉 clamp、queue 索引不回繞這兩個，只有極端值測試抓得到。

## 5. 本批發現的 bug（都已修正並記錄）

1. **設定位址解碼錯誤。** layer 的索引取錯位元，所有 layer 設定都沒寫進去。
2. **W 位元 wrap 比較錯誤。** 結束條件 `n+1 == n_end` 以 32 位元比較，wrap 之後永遠不成立，RUN 會跑過頭。**只有 W = 9 的測試抓得到。** 修正前的失敗 log 保留，mutant s4 會重現這個 bug。
3. **一個比較式在模擬中結果不對。** trace 中 n = 7、cap = 7，應該觸發 OVERWRITE，卻沒有。我**沒有查清楚**這是模擬器的問題，還是我誤解了 SystemVerilog 的位寬規則。處理方式：所有 ring 運算改寫進 `fv2_ring_chk`，運算元的位寬全部明確寫出，再用形式驗證證明。
4. **時序問題，也回頭更正了 G4。**
   - 序列器第一版 WNS 是 −8.4 ns。
   - 追查時發現：G4 的引擎時序沒有計入 descriptor 驗證路徑，因為 OOC 綜合不約束輸入埠。
   - 修正：引擎改為三級驗證，`accept` 要求 `start` 連續維持 4 個 cycle；序列器的 ring 運算元、檢查結果、位址計算各占一級。
   - 最終全部滿足 10 ns：

| 模組 | WNS |
|---|---|
| D1 | +1.03 ns |
| D2 | +0.57 ns |
| 序列器 P=1 | +0.04 ns |
| 序列器 P=4 | +0.10 ns |

5. **G4 的 hop 錯誤（在本批開頭更正）。** G4 把 speech 的 hop 算成 128，凍結值是 256。數字已重測，詳見 G04 報告開頭。

## 6. 成本

**面積（OOC，10 ns）：**

| | LUT | FF | DSP | WNS |
|---|---|---|---|---|
| 序列器 P=1（含引擎） | 2,820 | 1,854 | 12 | +0.04 |
| 序列器 P=4（含引擎） | 5,860 | 3,070 | 18 | +0.10 |

**每個 hop 的 cycle（SIM）：**

| | P=1 | P=4 |
|---|---|---|
| speech（hop 256） | 14,590，比純引擎多 2.1% | 4,216，多 7.5% |
| fault9（hop 128） | 3,775，多 7.5% | 1,520，多 21.9% |

以 100 MHz 計，speech 每個 hop 只需 146 µs，預算是 32 ms，工作比例 0.46%。

## 7. 判定

| 項目 | 狀態 |
|---|---|
| E24 | **PASS** |
| E25 | **PASS** |
| E26 | **PASS** |
| E15 | **PASS**。tag wrap 有 Lemma W 證明加上 W 掃描測試；engine2 有 P1–P9 有界證明。無界證明仍列為未完成。 |

**G5 Gate：PASS WITH DOCUMENTED SHORTFALLS。** 待補的項目：
- 尚未整合進 SoC（G7）。
- CPU 端成本仍是模型估計。
- speech 用的是固定種子的隨機輸入。
- GAP head 由 CPU 讀 frame，這部分不在硬體檢查範圍內。
- 序列器的時序餘裕很小，只有 +0.04 ns。

**下一步：**
- G6：certificate。C2 已判定 NO_GO，這裡要整理成負面結果的正式紀錄。
- G7：SoC 整合（CPU + 序列器 + 記憶體）與設計空間探索。
