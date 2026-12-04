# G4 報告：CPU 管線化與 MAC／dataflow 候選（2026-12-04）

**更正（G5，2026-12-04）：** 第一版把 speech 的 hop 算成 128，但凍結的主 hop 是 **256 樣本**（8 kHz 下為 32 ms，見 ADR-0011）。以下 speech 的數字都已改用 hop 256 重測，即時預算也一併更正；決策不變。

所有結果只存在本地，沒有推送。證據在 `evidence/g4/`（含 SHA256SUMS），決策見 ADR-0019。

## 1. CPU：移除單 cycle 乘法路徑

ADR-0018 要求的後續工作已完成。修改都放在副本 `rtl/v1_zmmul_p`，G3 核心與 1.0 原檔都沒動。共三步，每一步都重新量測時序：

| 步驟 | WNS（OOC，10 ns） | 約略 Fmax | 此時的關鍵路徑 |
|---|---|---|---|
| G3 核心（未修改） | −7.70 ns | 56 MHz | `custom_exec` 單 cycle 的乘加與捨入 |
| ① `custom_exec` 乘積先暫存 | −5.13 ns | 66 MHz | 移到 Zmmul ALU 乘法 |
| ② Zmmul 改成單一 33×33 乘法器、兩級管線（DSP 18→10） | −2.92 ns | 77 MHz | 移到 RQNT8 requant |
| ③ RQNT8 拆成三級 | **−1.06 ns** | **90 MHz** | — |

第三步之後，`custom_exec` 以外最差的路徑約 97 MHz。再多拆一級，最多只能再快約 7%，但每條自訂指令都要多花 1 個 cycle，所以停在這裡。

**驗證：**
- 自訂單元與 1.0 差分：200,432 筆，**0 不符**；mutant 被抓到。
- ISA 差分：10,174 條指令，**0 不符**；定向測試 10/10 通過；MULH 有號性 mutant 被抓到。
- 1.0 回歸全部 PASS。
- B1／B3 韌體分類 16/16。

**結果（fault9_v1，hop 128，各核心以自己的 Fmax 換算時間）：**
- B1 cycle 只增加 1.6–1.7%，但每視窗時間從 4.89 ms 降到 **3.11 ms**（GAP），6.36 ms 降到 **4.04 ms**（flat）。
- 和 PicoRV32 相比（4.10 ms／6.25 ms），**快 1.32 倍與 1.55 倍**。G3 的負面結論因此反轉，但這仍是 OOC 數字，G7 要在 SoC 中重量。

## 2. Dataflow 候選（E21）

先用分析模型估每個 hop 的工作量（屬 THEORETICAL，假設在腳本中印出）。以主模型（speech）為例：
- 以 hop 256 計，一個 hop 約 52k 次 MAC，引擎只需約 13.4k cycle。
- CPU 卻要約 58.9k cycle 處理每個輸出的 requant、ReLU 和存回。

**瓶頸在 MAC 以外的工作，不在 MAC 本身。** 因此候選設計同時處理這兩部分：

- **D0**：G2 的引擎。輸出原始 int32，由 CPU 做 requant。
- **D1**（`fv2_dot_engine2`，P=1）：引擎直接做 bias、RQNT8 與 ReLU，並把 4 個 int8 打包成一個字。
  - bias 從表讀取，每個輸出多花 1 cycle。
  - 一個 descriptor 對應一個位置，M = Cout。
  - 輸出格式就是下一層的輸入格式，不需 CPU 搬資料。
- **D2**（P=4）：D1 再加 4 條輸出通道 lane，同一個輸入字廣播給 4 條 lane。
  - 權重以 lane 交錯排列，每個 cycle 的 4 次讀取一定落在 4 個不同 bank。testbench 每個 cycle 都檢查，衝突 0 次。

同一流程、同一時脈（10 ns）的實作結果：

| | LUT | FF | DSP | WNS |
|---|---|---|---|---|
| D0 | 725 | 423 | 2 | +3.11 |
| D1 | 1,272 | 670 | 4 | +0.99 |
| D2 | 4,601 | 1,873 | 10 | +0.56 |

**時序更正（G5，見 ADR-0019／ADR-0020）：** 上表 D1／D2 的時序有漏洞。OOC 綜合不約束輸入埠，所以從輸入埠出發的 descriptor 驗證路徑沒被計時。改成先把 descriptor 存進暫存器之後，D1、D2 分別是 −3.0 ns 和 −3.7 ns，不符合 10 ns。

G5 把驗證拆成三級暫存器（取樣、span 乘法、檢查），`accept` 改為要求 `start` 連續維持 4 個 cycle。修正後：

| | LUT | FF | DSP | WNS |
|---|---|---|---|---|
| D1 | 1,404 | 1,230 | 4 | +1.03 ns |
| D2 | 4,552 | 2,444 | 10 | +0.57 ns |

決策不變。

## 3. 數值（E22）

期望值由合約重新推導，使用 oracle 的 `rqnt8`，與 RTL 獨立；推導出的類別也和 `Oracle.window` 相同。D1、D2 在下列三組資料上**全部逐位元一致**，共 2,978 個字：

1. **兩個凍結模型**各一個 hop 的完整排程：speech 43 個 job（hop 256）、fault9 45 個 job。
2. **requant 極端值**：用 bias 表一次掃過約 80 個值，涵蓋：
   - ±0.5 LSB 的平手（tie）
   - clamp 邊界（127／128／−128／−129）
   - shift 0、1、31
   - 負的 M、M = −32768
   - INT32 的極值
3. **±128 飽和乘積**，G = 1024，累加值 |acc| = 2²⁶；以及 M 不是 4 的倍數時的尾端 lane 與部分打包。

另外也驗證了：
- 錯誤 descriptor（OVERLAP、RANGE、ALIGN、LENGTH）完全不碰記憶體。
- abort 之後不再有任何存取，之後引擎仍可正常使用。

**負控制：7 個 mutant 全部被抓到。** 其中拿掉 clamp、queue 索引不回繞這兩個，**只有極端值測試抓得到**。

**pool（GAP 加總）** 在這個架構中由 CPU 執行，不在引擎內；其數值已由原生 C 與 oracle 的逐位元比對（E09）涵蓋。

## 4. 實際供料下的使用率（E23）

以下是引擎層級 SIM 的結果：

| 模型 | D1 cycle／hop | D1 使用率 | D2 cycle／hop | D2 使用率 | bytes/MAC（D1／D2） |
|---|---|---|---|---|---|
| speech（主，hop 256） | 14,282 | 91.7% | 3,904 | 83.9% | 2.07／1.32 |
| fault9 GAP | 3,521 | 73.7% | 1,236 | 52.5% | 2.22／1.47 |

- 發出期間的使用率是 99.5–100%。損失全來自每個 descriptor 的填充、排空與 bias cycle，集中在 G 小的層：fault9 conv1 的 G=2，D1 只有 47%，D2 只有 24%。
- 寫入佇列 stall 為 0–4 個 cycle。
- 分析模型與實測差距在 7% 以內。

## 5. 決策與發現的 bug

**決策（ADR-0019）：**
- D0 被 D1 支配，淘汰。
- D1 與 D2 都在 Pareto 前緣上。D2 需要 4 bank 交錯的權重記憶體，屬於 SoC 記憶體架構的改動。
- 因此 G5／G7 先整合 **D1**，P 留作 G7 設計空間探索的參數。
- 所有候選都遠低於即時預算：每個 hop 32 ms，90 MHz 下約 2.9M cycle。所以實際收益在於主動工作時間（耗能），不是可不可行。

**本批發現的 bug：**
- **D2 raw 模式的寫入 queue 索引沒有回繞。** 這是 RTL bug，由極端值測試抓到，已修正。修正前的失敗 log 保留，mutant m3 會重現這個 bug。
- **testbench 的 RANGE 測試用了一個其實合法的 footprint。** 已修正。

## 6. 狀態與限制

- E21、E22、E23：**PASS**（自評，等待獨立審查）。
- **G4 Gate：PASS WITH DOCUMENTED SHORTFALLS。** 限制如下：
  - D1／D2 的 CPU 端成本是模型推估，要到 G7 才實測。
  - speech 的 job 使用固定種子的隨機輸入（數值結果與資料無關；CWRU 用的是真實資料）。
  - engine2 的形式驗證 harness 留到 G5。
  - 時序都是 OOC，不含 SRAM macro。

**下一步（G5）：**
- 硬體狀態 ring：tag／epoch／invalidation，補上 E15 的 tag wrap。
- engine2 的形式驗證。
- 多位置 descriptor 或 descriptor FIFO，改善 G 小的層的使用率。
