# G6 報告：Certified head（2026-12-05）

所有結果只存在本地，沒有推送。決策見 ADR-0021，定理見 `spec/cert_theorem.md`，證據在 `evidence/g6/`（含 SHA256SUMS）。

## 0. 為什麼 C2 判定 NO_GO 後，G6 仍要做工程

規範把 E27–E31 列為「工程必要」項目：不能刪除，也不能降低標準。ENGINEERING_COMPLETE 要求所有 E 項目通過，即使研究結果是負面也一樣（§11）。

因此 G6 的作法是：把 certified head 做成**正確、經過驗證的選配功能**，並如實量測它的成本。研究上的假設維持「不成立」。

## 1. 做了什麼

**`fv2_cert_unit`（逐列處理）**，支援兩種界限方案：
- pairwise margins：K(K−1) 列；
- 每類別的 logit 區間：K 列。

**可信的上界 U：**
- U_j = relu(rqnt8(B1_j + Σ_f xmax_f·Pos_jf))，由硬體計算。
- xmax 是序列器在引擎寫入 frame 時順便記錄的每個 frame 最大值，EPOCH 時清零。
- 軟體寫不到 U，也寫不到 xmax。

**`fv2_seq` 新增 CERT 項目：**
- 引擎寫出的每個 packed h 字，都會被 cert unit 監聽並逐一處理。
- class-only 模式下，一旦取得證書，就 abort FC1 並 drain，只回報類別。
- 沒有取得證書時，或在 full 模式下，執行 FC2 並輸出 logits。
- `cancel` 會中止目前的 job 並 drain。

**`CERT_EN` 參數：** 設為 0 時完全不產生 cert 硬體。

**證書格式與獨立檢查器：** 證書格式為 `fv2-cert-v1`；檢查器是 `reference/cert_checker.py`，與 oracle、runtime 和 RTL 都沒有共用程式碼。

## 2. 發現並更正的安全性漏洞

C2 曾宣稱「metadata 被竄改時，只會退回完整計算，不會給出錯誤證書」。**這個說法不成立。**
- 原因：提早結束時，某個 U_j 被低估的單元可能根本還沒被檢查，證書就已經發出。
- 修正：U 改由硬體根據硬體自己記錄的 xmax 計算。
- 加上檢查器會重新推導 U 和 xmax，竄改 U 或 xmax 的證書全部被拒絕。

## 3. 驗證結果

| 項目 | 結果 |
|---|---|
| E27 定理與位寬 | `spec/cert_theorem.md`；4 個凍結模型的所有位寬義務都成立；所有產生的視窗中，不安全的證書為 0，Lemma 1 都成立 |
| E28 獨立檢查器 | 11 組 RTL 執行：真實證書 **430/430 接受**，攻擊 **5,043/5,043 拒絕** |
| E29 輸出合約 | 共 11 組 CERT 情境，全部 PASS，詳見下方 |
| E30 方案與策略 | 見 §4 |
| E31 形式驗證 + 窮舉 | 有界形式驗證（縮小實例）＋縮小範圍的 RTL 窮舉 oracle，詳見 §3.1；**PASS** |

E29 涵蓋的情境：
- 輸入種類：隨機、真實語音（tune split）、定向提早結束模型、平手模型；
- P = 1 和 4，兩種方案；
- 在 5 個不同階段執行 cancel；
- 實際觀察到的行為：
  - 提早結束：消耗 0–11 個單元時 abort；
  - fallback：平手模型 13/13 都退回輸出 logits，並依平手規則選 class 0；
  - 每次 head 之後，ring 中的 frame 仍然逐位元正確。

另外，19 組模擬全部通過，包括 G5 回歸和 `CERT_EN=0` 版本。

**本批發現的 harness bug：** PDR 第一次回報的反例中，trace 其實顯示 U = b1，數值是對的。問題出在 harness 用階層參考讀取模組內部的記憶體，yosys 對這種寫法的求值有誤。已改成透過模組的輸出埠檢查。

### 3.1 E31 細節

**實例：** `fv2_cert_unit` RTL，K=3、H=2、T=1。harness 自己寫入所有表格；U 由 unit 的 UCOMP 從自由的 B1 算出；h 在 [0, U] 內自由取值。
- 原始範圍（W2、B2 到 ±8）下，PDR 約 2,350 s 逾時，沒有結論。
- 因此改用 SMALL 實例：W2 ∈ [−1,1]、B2 ∈ [−2,2]、B1 ≤ 3、WL=8。

**性質：**
- 取得證書時，類別必須等於真正的 argmax（平手取低索引）；
- 沒有 contract error；
- steps ≤ H；
- U 正確。

**有界形式驗證（abc bmc3）：**

| 工作 | 結果 |
|---|---|
| pairwise | 第 0–83 frame 無違反 |
| class | 第 0–63 frame 無違反 |
| 深度涵蓋檢查（「H 個 step 全部完成且 idle」必須能到達） | pairwise 在 frame **79**、class 在 frame **55** 到達 |
| `mut_nonstrict`（`>0` 改 `>=0`） | frame 51 被抓到（平手時發出錯誤證書） |
| `mut_norelease` | 到深度 90 都 PASS，原因見下 |

一個完整交易都落在檢查範圍內：pairwise 79 ≤ 83，class 55 ≤ 63。完整交易包括寫表、UCOMP、INIT、掃描、兩個 step 及其掃描。所以從 reset 開始的一整筆交易都被檢查過。這是**有界**結果；PDR 在 SMALL 上對正確設計仍逾時，所以**不宣稱無界證明**。

**RTL 窮舉 oracle（xsim）：**
- 範圍：W2 ∈ {−1,0,1}^6、B2 ∈ {−1,0,1}^3、U ∈ {0,1,2}^2（由 unit 從 B1 算出）、所有 h ≤ U，每個方案 708,588 個 case。
- 每個 case 在 box 之後及每個 step 之後，RTL 的（certified, class）都必須**等於**精確的 box 測試。

| 執行 | 結果 |
|---|---|
| pairwise | ALL PASS，949,776 次取得證書 |
| class | ALL PASS，812,592 次取得證書 |
| `mut_nonstrict` | 821,022 個錯誤 |
| `mut_norelease` | 174,171 個錯誤 |

**獨立交叉檢查：**
- Python brute force 直接列舉 box 的角點，算出的證書數完全相同；
- testbench 也檢查每個值被取到的次數相等。

**為什麼 `mut_norelease` 過得了形式驗證，卻過不了窮舉：** 沒有釋放 box 項時，界限只會更保守。所以這個 mutant 不會發出錯誤證書，只會漏掉證書。形式驗證只檢查 soundness；窮舉檢查的是「完全相等」，同時涵蓋 completeness。兩種方法互補。

**本批發現的 testbench bug：** 第一次窮舉兩個方案都報 ALL PASS，而且證書數都是 1,000,755。這不可能：pairwise 和 class 的次數不該相同，也和 brute force 對不上。
- 原因：列舉用 `automatic int wc = wcode, bc = bcode;` 搭配就地 `wc /= 3` 解碼，xsim 2022.2 解錯了（`wcode=0` 得到 W2 = −1 −1 0 0 0 0）。所以那次執行沒有涵蓋宣稱的範圍。
- 修正：改成不修改變數的解碼。錯誤的結果保留為 `exh_result_bad_decode.txt`。repo 中沒有其他 testbench 用這種寫法。

**序列器 mutants：** 重新對目前的 `fv2_seq.sv` 產生 11 個，**全部被殺**。
- 其中 s9（`cert_noabort`）原本存活，因為沒有測試檢查 abort 是否真的發生。
- 現在 class 模式的證書測試集會在 RUN 前把 sentinel 寫進 hidden buffer 尾端，結束後檢查它沒被覆寫。

## 4. 成本（E30）

量測條件：真實語音、hop 256、P = 1。數字是每個視窗 head 的 cycle（中位數；ORACLE_HINDSIGHT 為平均）。

| 策略 | pairwise | class |
|---|---|---|
| ALWAYS_FULL（不算界限） | 2,147 | 2,147 |
| 證書 + 完整輸出 | 5,601 | 3,010 |
| 證書 + 提早結束 | 5,539 | 2,948 |
| 理想上限（事先知道何時能結束，界限不花成本） | 2,077 | 2,083 |
| **整個 hop 的速度（相對 ALWAYS_FULL）** | 0.81（理想 1.005） | 0.95（理想 1.004） |

**真實語音的每個視窗都要等到 16 個 hidden unit 全部算完才取得證書**，所以就算擁有完美的事後資訊，也省不到 0.5%。

**面積與時序（序列器 P = 1，OOC，10 ns）：**

| 組態 | LUT | WNS |
|---|---|---|
| 無 cert | 2,854 | +0.03 ns |
| + pairwise 單元（單元本身 2,477 LUT） | 6,174 | −6.0 ns（約 62 MHz） |
| + class 單元（單元本身 1,595 LUT） | 5,302 | −5.4 ns（約 65 MHz） |
| 第一版全平行的 pairwise 單元（已淘汰，僅作紀錄） | 28,229（單元本身） | — |

**決策：** SoC 預設使用 ALWAYS_FULL，並以 `CERT_EN=0` 建置。certified head 保留為經過驗證的選配功能；不宣稱任何加速。

## 5. 判定

| 項目 | 狀態 |
|---|---|
| E27 | **PASS** |
| E28 | **PASS** |
| E29 | **PASS** |
| E30 | **PASS** |
| E31 | **PASS**（有界形式驗證 + 縮小範圍窮舉；無無界證明） |

研究假設 H-C：**NOT_SUPPORTED**。

**G6 Gate：PASS WITH DOCUMENTED SHORTFALLS。** 限制如下：
- 不支援 GAP head。
- 提早結束的粒度是 4 個單元，而且 pairwise 方案的處理速度跟不上引擎。
- 開啟 cert 的版本只有約 62–65 MHz。
- 形式驗證是有界的（一整筆交易），而且只做縮小實例；PDR 沒有結論，所以沒有無界證明。實際位寬靠位寬義務、模擬和檢查器活動來保證。
