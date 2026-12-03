# G0 報告：保全、查新、可行性（第一批，2026-12-03）

**G0 判定：`INDETERMINATE`，尚未通過 GO。** 精確串流重用（H-R）在 pilot 中得到強力支持。分類證書（H-C）可以做到 0 錯誤，但淨效益偏小。兩者合起來（H-J）目前只有 1.02–1.13 倍，達不到研究門檻的 1.20 倍，也只在部分成本假設下勉強過 G0 的 10% 門檻。INT4 路線（H-P）在 Fault-V 現有資料通路上不成立。另外，pilot 用的資料集太簡單，上面這些數字都偏樂觀。依規範 §8.1，在補上較難資料的 pilot、並取得人類核准之前，不進行大規模的 RTL 修改。

所有數字都屬於 SIM（模擬）、THEORETICAL（理論）或 ROUTED-OOC（獨立模組佈線）等級，不是實板量測，也不是 ASIC 結果。證據 ID 對照見 [evidence/INDEX.md](evidence/INDEX.md)。

## 1. 這次實際做了什麼

| 項目 | 結果 | 證據 |
|---|---|---|
| 保全原版 | 用 HTTPS 另外 clone 一份到 78ac5da（等於 origin/main，乾淨）。本地 tag `baseline/fault-v1-diamond-20261203`，**未推送**。研究分支是 `research/fault-v2-diamond`。對 6,565 個追蹤檔做 SHA256；W26 交付包自檢 `PACKAGE_CHECK PASS`（599 個 hash 一致，H0/H1 的 OASIS 與 GDS 等價）。原 repo、原本的本地 clone 和 W24/W25/W26 都沒有改動 | EV-G0-BASELINE、ADR-0001 |
| 工具盤點 | 可用：Vivado 2022.2、iverilog 12，以及 LibreLane 映像檔內的 Yosys 0.62、OpenROAD、OpenSTA、SBY、KLayout、Magic、Netgen。**缺少**：RISC-V GCC、Spike、Verilator、SMT solver（因此正式形式驗證 BLOCKED） | EV-G0-DOCTOR |
| 原版架構閱讀 | 逐模組列出瓶頸假設；FPGA 與 ASIC 的 RTL 差異只在記憶體、SoC 黏合邏輯和 IO | [docs/baseline/BOTTLENECKS.md](docs/baseline/BOTTLENECKS.md) |
| 競賽規則 | 第 27 屆官方頁面已擷取。**公開頁面沒有找到 AI 使用規則**，需要人類寫信向主辦單位確認 | [docs/competition_rules_27th.md](docs/competition_rules_27th.md) |
| 文獻查新 | 17 筆，只讀到摘要層級；規範點名的 2 篇線索找不到；全文都還沒讀 | [RELATED_WORK.md](docs/research/RELATED_WORK.md)、novelty_matrix.csv |
| 數值契約 | 全域時間因果語意、與 RQNT8 相同的 requant、定理 R 與定理 C 的證明草稿、位寬證明 | [spec/numeric_contract.md](spec/numeric_contract.md) |
| 真實資料 pilot | CWRU，依錄音（負載）分組；test 負載封存、完全沒讀；每個視窗都和獨立 oracle 比對 | EV-G0-PILOT |
| 硬體微原型 | 認證器 RTL：對 golden **0 error**，6 個 mutant 全部抓到；Vivado OOC 已佈線 | EV-G0-RTL-SIM、EV-G0-OOC |
| 縮小模型窮舉 | 590 萬個狀態，**0 個不健全的證書**；非嚴格版本（負控制）產生 28.5 萬個反例 | EV-G0-EXHAUSTIVE |

## 2. Pilot 設定

- 資料：CWRU 12 kHz 驅動端，4 類（normal、IR007、B007、OR007@6）× 4 種負載，共 16 個檔案，都有 SHA256。依錄音分組（ADR-0002）：train 用 load 0/1，tune 用 load 2，test 用 load 3（**封存**）。所有指標都在 tune 上計算。
- 模型：全域因果 Conv1D，三層 `1→8 (k8,s4) → 16 (k4,s4) → 16 (k4,s2)`，接 FC1 `512→16`（ReLU、RQNT8），再接 FC2 `16→4`。視窗 1,024 點，總 stride 32，T = 32 frames。訓練後量化；requant 的語意和 Fault-V 1.0 的 RQNT8 完全相同。
- 準確率：tune 上 FP32 與 INT8 都是 **100%**。**這組資料太簡單**，會讓證書的認證率與效益被高估。
- 成本模型：只計算運算次數（op count）。界限運算（bound op）每次相對於 MAC 的權重分三種情境：1（基準）、2（保守，接近軟體實作）、以及「硬體重疊」（每步的更新藏在 MAC 後面，只計初始化成本）。這些只是估計，**不是 L2 cycles**。

## 3. 正確性（硬限制）

| 檢查 | 結果 |
|---|---|
| 串流引擎對獨立 oracle（frames、hidden、logits、class 全部逐項比對） | hop 128：**6,612 / 6,612** 個視窗完全一致；其他 hop 抽查 2,279 / 2,279；人工邊界串流 153 / 153 |
| 所有證書變體（36 種）對完整 INT8 的分類 | **0 mismatch** |
| reset、gap 後的新 epoch | 與 oracle 完全一致 |
| 負控制：ring 太小 | 會觸發 `StaleRead`，不會讀到舊值 |
| 非法 hop（不是 32 的倍數） | 會被拒絕 |
| B6 全視窗重算 | 與 oracle 一致；實測 83,456 MAC，與解析式相符 |
| RTL 認證器對 Python golden | 612 組序列、9,619 步，0 error；6/6 個 mutant 被抓到（包括嚴格大於改成大於等於、合約檢查被移除） |

第一次執行中途崩潰（`StaleRead`），根本原因是冷啟動時 ring 容量不足，已經修正，紀錄保留在 `evidence/runs/g0_pilot_20261203T073830Z_38779dba/FAILED.md`。

## 4. 效益（op-count 估計，CWRU tune，warm 視窗）

| hop | B6 work | B7 work | B7 相對 B6 | head 佔 B7 比例 | Amdahl 上限 B9/B7 | B9/B7（權重 1） | B9/B7（權重 2） | B8/B6 |
|---|---|---|---|---|---|---|---|---|
| 64 | 91,712 | 13,376 | **6.86×** | 61.7% | 2.61 | **1.147** | 1.033 | 1.019 |
| 128 | 91,712 | 18,496 | **4.96×** | 44.6% | 1.81 | **1.102** | 1.023 | 1.019 |
| 256 | 91,712 | 28,736 | 3.19× | 28.7% | 1.40 | 1.064 | 1.015 | 1.019 |
| 512 | 91,712 | 49,216 | 1.86× | 16.8% | 1.20 | 1.036 | 1.009 | 1.019 |

在 hop 128 的硬體重疊情境下（每步更新藏在 MAC 後面，只計 928 個初始化 op），B9/B7 約為 **1.13×**。

主要的證書變體是 `hm-meta-w2-incr`：認證率 100%，head MAC 從 8,256 降到 5,242（平均算 16 個 hidden unit 中的 10.2 個），bound ops 1,297。

觀察到的現象（D1）：證書單獨使用時幾乎沒有作用（B8/B6 = 1.02），要先做重用，讓 head 變成主要成本之後，證書才有價值。hop 越小，這個交互作用越明顯。

證書形式的迭代（兩輪，見 ADR-0003）：
1. 以 frame 為單位處理 FC1 輸入（24 種變體）：認證率最高 99.6%，但界限成本約 12.6k ops，**淨效益 0.6×（變慢）**，所以否決。
2. 改成以 hidden unit 為單位，並且增量更新 pairwise margin（12 種變體）：效益最好的就是上表那組。

## 5. H-P（INT4 加上 INT8 回退）

認證率 57%。head 成本相對 INT8 是 0.92×（假設 INT4 MAC 成本是 INT8 的一半）或 1.42×（假設成本相同）。Fault-V 1.0 的 DOT8 每拍產生的乘積數和 DOT4 一樣，所以現有硬體適用的是 1.42× 這個情境。**結論：在 Fault-V 資料通路上不支持 H-P。** 只有另外做出原生 2 倍吞吐的 INT4 通路才可能翻盤，而這會增加面積。建議列為 `REJECTED_OPTIONAL` 候選，最終狀態到 G6 再決定。

## 6. 資源與預算

- **36 KiB 分區**：hop 128 時資料區共 13,848 B，在 DMEM 加 scratchpad 的 20 KiB 以內。其中權重 10,112、activation 928、tag 148、metadata 32、輸入 196、界限表 1,408、stack 1,024（估計）。程式碼放 16 KiB IMEM，大小還沒量。hop 512 時是 15,624 B（ADR-0004）。
- **認證器 RTL**：12 條 lane 平行、32-bit。XC7Z020 OOC 佈線後 2,749 LUT（5.17%）、401 FF、0 DSP、0 BRAM，100 MHz 下 WNS +4.884 ns。L 的最大值是 516,233，用 21 位元就夠；改成序列化單 lane 預計可以大幅降低 LUT（ADR-0005，下一個實驗）。

## 7. 對照 GO 條件（規範 §8.1）

| 條件 | 狀態 |
|---|---|
| exact mismatch 為 0 | ✅（pilot 範圍內） |
| 數學成立條件明確，且和最接近的研究有具體差異 | ⚠️ 數學：證明草稿加縮小模型窮舉，有了。差異：D1–D3 只到摘要層級；規範點名的兩篇最接近的 C2 論文**找不到** |
| 固定 36 KiB 資源模型可行（逐分區） | ✅（程式碼大小待量） |
| 兩個機制各自有可信作用 | ⚠️ 重用很強（4.96×）。證書單獨使用只有 1.02×，要和重用結合才有用 |
| joint 相對強基準 B7 有 10% 以上的潛在 L2 改善，且 overhead 與最壞情況可接受 | ⚠️ 1.102（權重 1）、1.023（權重 2）、約 1.13（硬體重疊）。對成本權重很敏感。最壞情況 B9 不超過 B7 的 1.10 倍（因為 100% 認證，回退不可能發生在這組資料上） |
| 資料不是刻意挑選的 | ⚠️ 不是刻意挑選，但 CWRU 0.007" 太簡單，**不具代表性** |

**判定：INDETERMINATE。** 已用完兩輪證書形式修正。規範允許在「block order／bound reuse／主模型／狹義架構」上再迭代最多兩輪；在此之前，下一步應該是補上較難資料的 pilot，而不是再調整證書。

## 8. 最大的研究風險（照實列出）

1. **GAP-head 替代模型。** 如果把 head 換成 global average pooling，讓 head 也能 rolling 重用，同時準確率相同，那麼「重用加 GAP」的成本大約只有 B7 的 10,240，會比 B9 在 hop 128 時的 16,410–16,780 更低，C2 在這個任務上就沒有存在意義。只有在需要位置敏感的 head 才能維持準確率的較難任務上，C2 才成立。下一個 pilot 必須直接測這一點。
2. **新穎性。** 精確重用（StreamiNNC、TinyDéjàVu）、精確 partial-sum 提前終止（SnaPEA、arXiv:2608.06177）、區間界限（IBP）都是既有研究。Fault-V 只能主張 D1–D3 這種較窄的系統性差異，而且必須讀完全文才能確認。
3. **成本模型與實際 cycles。** Fault-V 1.0 的供料瓶頸（每 4 個 MAC 至少 5 個 FSM 狀態、全域只能有一筆未完成交易）會稀釋 MAC 節省的效果，G2 必須實際量測。
4. **資料。** CWRU normal 檔案的取樣率可能不同（待查）；以負載分組時，每類只有 2 份訓練錄音。

## 9. 需要人類決定的事項

1. **研究方向（G0 核准）**，建議三選一：
   - (a) 照目前方向補做較難資料的 pilot：Paderborn 跨工況，或 Speech Commands 依 speaker 切分。同時測 GAP-head 替代模型。完成後再判定 GO 或 NO_GO。**這是我的建議。**
   - (b) 把主要貢獻改為 H-A：解耦供料，加上使用目前閒置的 SRAM 第二讀取埠。這是以高 MAC 利用率和記憶體排程為題目的備選方向。
   - (c) 兩者並行，但都以 P0 證據為先。
2. **競賽資格**：AI 使用規則、1.0 是否算「同樣作品」、公開 GitHub 與匿名原則，都要寫信向主辦單位確認（見 competition_rules_27th.md）。
3. 是否同意把研究分支或 tag 推送到 GitHub。在你同意之前，一律只保存在本機。

## 10. 申報摘要草稿（只陳述已驗證的事實，不宣稱任何未測量的成果）

> Fault-V 2.0 研究在固定 36 KiB 晶上記憶體的 RISC-V SoC 中，結合全域時間因果卷積的精確狀態重用，以及可證明與完整 INT8 模型分類一致的整數證書，用於連續感測分類。數學上，我們以單調再量化與區間極值推導 hidden-major pairwise-margin 證書，並設計輸入合約檢查，確保錯誤的 metadata 只會導致回退，不會產生錯誤分類。目前在公開軸承資料的模擬中，受檢的 9,044 個視窗與獨立參考模型逐位元一致，所有證書與完整 INT8 的分類 0 不一致。至於加速與能耗，目前尚無實測結果，將在後續階段以實板與 ASIC 流程驗證。

## 11. 下一步（等核准期間，先做不依賴方向的基礎工作）

- 完成文獻全文閱讀（StreamiNNC、TinyDéjàVu、ACCO、SnaPEA、2608.06177），並到 IEEE Xplore 搜尋兩篇找不到的線索。
- 確認 CWRU normal 檔案的取樣率；下載 Paderborn 或 Speech Commands 並登錄 SHA256、授權與分組規則。
- 安裝 RISC-V GCC、Spike、Verilator 和 SMT solver（屬本機工具，可逆），解除 G1、G3 與形式驗證的阻塞。
- 序列化認證器（ADR-0005）；為 G2 的效能計數器設計做準備。
