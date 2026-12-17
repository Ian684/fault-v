# G10 報告：預先登錄的正式基準測試（2026-12-12）

所有結果只存在本地，沒有推送。

依據文件：
- 登錄：ADR-0024，以及 `benchmarks/g10/registry.json`（第 2 階段在 e2cd0de 凍結）。
- 基準組：ADR-0025、ADR-0026、ADR-0027。
- 凍結與修訂：ADR-0028（§7 格子分類；§8 指名重跑）。

證據類別：判定全部是 **SIM**（xsim cycle 計數）。§5 的資源與時脈另外標示類別：ROUTED（G8 路由後）、SYNTH-OOC（只有核心）、ASSUMED。板上量測（ADR-0024 §8）為 **NOT_RUN**：agent 的板子存取已在 2026-12-11 移除。

## 1. 執行

- 正式執行：`evidence/runs/g10_frozen_20261210T085408Z_e2cd0de`，於 2026-12-10 08:54Z 開始，2026-12-12 完成。
- 一共 1,992 筆紀錄：
  - OK 1,356 筆；
  - REJECTED_CAPACITY 330 筆，全部是 2.0 組態（B6、B8、B9、B10 各 60 筆，B7 90 筆）：kws10_primary_flat 在 hop 1024／2048，以及 B7 的 kws10_gap 在 hop 2048，模型需要 23,696 B，超過 2.0 SoC 的模型容量 18,432 B（編譯期檢查，ADR-0028 §7）；
  - 1.0 SoC 和外部核心（B0–B5）放不下 kws10（ADR-0027 §2），這些組合在登錄表的 metadata 就已排除，沒有產生紀錄，不在 1,992 筆之內；
  - NOT_APPLICABLE 306 筆（ADR-0028 §7）；
  - ERROR 0 筆，MISMATCH 0 筆。
- 1,356 筆 OK 的紀錄都標記 `exact=True`：每個 hop 的類別都與 oracle 完整重算的結果相同。
- 分析程式 `analyze.py` 的 sha256 為 19b01477…，與登錄值相同。`summary.json` 的 sha256 為 3b9d85b7…。
- 存證副本放在 `evidence/g10/`，內容包括：
  - summary、pairs_table、meta；
  - 重跑清單與 RESUMED；
  - 1,992 筆紀錄各自的 sha256，以及 SHA256SUMS。
- 中斷與重跑：
  - 2026-12-10 停機一次（RESUMED.txt）；
  - 2026-12-12 02:30 Windows 自動重開機一次。
  - 共 8 筆 ERROR 依 ADR-0028 §8 指名重跑（清單：`rerun_20261212.txt`）：
    - 6 筆被重開機中斷；
    - 1 筆是停機時留下的空紀錄；
    - 1 筆是 cp950 解碼當掉。
  - 舊紀錄保存在新紀錄的 `superseded_record` 欄位裡。
  - 結果：8 筆重跑全部 OK 且 exact。第一次的結果都沒有數據（ERROR），所以不存在「先失敗後通過」的設計問題。
  - 另有 8 筆紀錄帶 `superseded_record`。這些是 prepare 階段的 ERROR，在 2026-12-10 resume 時由前置檢查分支依 §7 重新分類（7 筆 NOT_APPLICABLE、1 筆 REJECTED_CAPACITY），不是重跑。

## 2. 預先登錄的判定（主格：kws10_primary_flat、hop 256、L2，30 位測試說話者）

下表的 L2 都量到輸出類別字。B6 在 EPOCH 和讀取重送視窗前打時間戳，計入 FIFO 讀取。B10、B7 在複製當前 hop 的輸入後打時間戳。見 ADR-0024 §5、ADR-0025 §2 及 `benchmarks/g10/board/README.md`。

| 列 | 規則（ADR-0024 §7） | 量測（中位數，95% CI） | 判定 |
|---|---|---|---|
| R01 / H-R | B6/B10 ≥ 2.0，CI 排除 1，B10 精確 | **34.50×**，[34.40, 34.63]，30/30，exact | **SUPPORTED** |
| R02 / H-C | B10/B9 > 1，類別不符 0 | **0.980×**，[0.980, 0.980]；憑證率 99.92%，類別不符 0 | **NOT_SUPPORTED**（與 G0/G6 預期一致） |
| R03 / H-J2 | B7/B10 ≥ 1.20，CI 排除 1 | **1.096×**，[1.093, 1.101]；CI 整段低於 1.20 | **NOT_SUPPORTED**（不是 indeterminate） |
| R04 / H-A | 合法供給利用率 ≥ 80%，**且**在相同資源下對 A0（B2）有 Pareto 增益 | 利用率 **89.9%**；供料邏輯比 A0 大（§5.1） | 利用率 SUPPORTED；Pareto NOT_SUPPORTED → 整列 **NOT_SUPPORTED** |
| R05 | B6/B10 ≥ 2×，MAC 減少 ≥ 40%，次要領域完整報告 | 34.50×；MAC 1,461,408 → 52,384（**−96.4%**）；pu3 和 f9 全部報告 | **SUPPORTED** |

spec §11 延伸目標：
- B6 ≥ 3×：達成（34.5×）。B6 從讀取重送視窗前量起，B10 從複製當前 hop 的輸入後量起，兩者都量到類別字。
- B7 ≥ 1.5×：未達成（1.096×）。B7、B10 都從複製當前 hop 的輸入後量到類別字。

## 3. 怎麼讀這些數字

- **R01/R05：** 主格 B6/B10 的 L2 比為 34.5×，MAC 少 96%。B6 從讀取重送視窗前量起，B10 從複製當前 hop 的輸入後量起，兩者都量到類別字。
  - hop 越大，可重用的部分越少，倍數也越低：kws10 flat hop 512 為 20.3×；kws10 GAP 從 hop 256 到 2048 依序為 19.4×、13.7×、8.6×、4.9×。
  - 有資料的 16 格，幾何平均是 10.2×。
- **R03：** 相對於同一顆 SoC 上用軟體維持狀態的 B7，硬體的增益只有 1.10×（主格）。B7、B10 的 L2 都從複製當前 hop 的輸入後量到類別字。
  - 這是本專案的主要負面結果：大部分增益來自「狀態重用」這個演算法，而不是硬體與軟體的聯合設計。
  - 各格範圍：pu3 flat hop 32 為 0.84×（B7 較快），pu3 flat hop 256 為 1.53×。
  - 有資料的 15 格，幾何平均是 1.14×。
- **R02：** 憑證幾乎都成功：kws10 為 99.9%，pu3 為 100%，f9 為 99.5%。即使如此，B9 仍比 B10 慢 2–11%：計算上界的工作量比提早停止省下的還多。B6→B8 也一樣：主格慢 0.04%（0.9996），pu3 和 f9 慢 0.4–0.6%。
- **R04：** 引擎的供料確實改善了（利用率 14% → 89.9%），但代價是更多邏輯。預先登錄的條件是「相同資源下的 Pareto 增益」，所以不成立。詳見 §5.1。
- **外部與 1.0 基準（只有 pu3 和 f9 有資料）：** B10 相對於各基準的倍數，取 10 格的幾何平均：

  B0–B5（含 B5P）使用預載至 DMEM 的資料，取相鄰視窗完成標記之間的 SIM cycles，視窗數受容量限制。B10 使用串流輸入，L2 從複製當前 hop 的輸入後量到類別字。時間比以各自時脈換算，外部核心採 core-only OOC 時脈，B10 採路由後的 SoC 時脈（§5.2、ADR-0027）。

  | 基準 | B0 | B1 | B2 | B3 | B4 PicoRV32 | B5P CV32E40P | B5 CV32E40P+XPULP |
  |---|---|---|---|---|---|---|---|
  | cycle 比 | 546× | 16.8× | 13.2× | 53.0× | 40.9× | 9.2× | 3.5× |
  | 各自時脈下的時間比（§5.2） | 840× | 25.9× | 20.4× | 81.5× | 31.5× | 11.3× | 5.9× |

  - 差距最小的一格是 pu3 GAP hop 32 對 B5：cycle 比只有 1.03×。
- **Paderborn（6 個軸承）和 CWRU fault9（9 個單位）** 的單位數少於 30，標記為 `limited`，依登錄規則不計入任何判定。

## 4. 模型準確率與類別一致性（E48）

準確率是模型本身的性質，與硬體主張分開（ADR-0024 §5）。數字來自 G1 凍結後只做一次的 test 評估（ADR-0014）。

對應關係已核對：G1 評估過的模型檔，就是 G10 執行的模型檔。git blob ID 與 `registry.json` 的 `model_oids` 相同；kws10 的 sha256 也與 G1 紀錄相同。

| G10 模型 | test 範圍 | FP32 | INT8 | INT8 − FP32 | macro-F1 | INT8 95% CI | 混淆矩陣 |
|---|---|---|---|---|---|---|---|
| kws10_primary_flat | 239 位說話者、4,074 段 | 69.2% | 65.7% | −3.5 pp（未達 ≤2 pp，E07 WAIVED） | 0.656 | 62.3–68.8%（說話者 bootstrap） | `evidence/g1/test_once/kws10_primary_flat.json` |
| kws10_gap（QAT） | 同上 | 62.8% | 64.7% | +1.9 pp | 0.646 | 61.4–67.8% | `evidence/g1/test_once/kws10_gap.json` |
| pu3_flat | 6 個測試軸承、59,136 個視窗 | 54.5% | 54.5% | 0.0 pp | 0.519 | 21.8–83.3%（軸承 bootstrap） | `evidence/g1/test_once_pu/pu3_flat.json` |
| pu3_gap | 同上 | 46.3% | 46.5% | +0.2 pp | 0.460 | 13.5–79.8% | `evidence/g1/test_once_pu/pu3_gap.json` |
| f9_flat、f9_gap | 前導領域，沒有做 test 準確率評估 | — | — | — | — | — | — |

**類別一致性（本次 G10）：** 1,356/1,356 筆 OK 紀錄的每一個 hop，類別都等於 oracle 完整重算的類別。B8/B9 被憑證的 hop 只輸出類別，那個類別也必須完全一致。

## 5. 補充：資源、時脈與冷開機（不是登錄的主張；程式不在 hash 鎖定範圍內）

### 5.1 資源與 R04 的 Pareto 判斷（ROUTED）

資料來源：G8 的路由後 checkpoint（K1_50、K4_50），用 `fpga/g10_pareto/hier.tcl` 以 hierarchical depth 12 重新讀取，只讀不寫。報告與 checkpoint 的 sha256 都在 `evidence/g10/pareto/`。

| 範圍 | A0／B2（K1_50，1.0 SoC） | B10（K4_50，2.0 SoC） |
|---|---|---|
| 整顆板上設計 | 5,785 LUT／3,207 FF／9 BRAM／9 DSP | 10,706 LUT／5,981 FF／14 BRAM／25 DSP |
| 供料／點積引擎 | `u_acc` 1,288 LUT／435 FF／3 DSP | `u_seq` 2,996 LUT／1,830 FF／12 DSP；其中 `u_eng` 1,766 LUT／848 FF／4 DSP |
| 引擎利用率 | 14%（G2 微測試：0.57 MAC/cycle） | 89.9%（主格，約 3.6 MAC/cycle） |
| 路由後時脈 | 50 MHz 收斂；76.9 MHz 失敗 | 76.9 MHz 收斂；100 MHz 失敗 |
| 速度（pu3/f9，幾何平均） | 1× | cycle 13.2×；各自時脈 20.4× |

表中的速度比以 B2 的 DMEM 預載模式量相鄰視窗完成標記之間的 cycles，B10 則採串流 L2，從複製當前 hop 的輸入後量到類別字。時間比使用兩顆 SoC 各自的路由後時脈（§5.2）。

**判斷：** B10 在速度和時脈上較好，但 LUT、FF、DSP 都較多。光是引擎本身（`u_eng`）就比 A0 多 37% 的 LUT，所以 H-A1 的「≤ 1.0 加速器邏輯」條件也不成立。兩者互不支配，因此不是「相同資源下的 Pareto 增益」，R04 判為 NOT_SUPPORTED。

純描述、不算主張：以引擎 LUT 正規化，每個 LUT 的 MAC/cycle 是 A0 的約 4.6 倍。資源的增加並沒有抵銷增益（hypotheses.yaml 的 falsified_if），但登錄的規則是「相同資源」，所以不改判定。

K4 的 SoC 裡還留著沒被 B10 使用的 1.0 加速器（1,286 LUT）。拿掉它會讓整顆 SoC 變小，但這需要重新建置，本次沒做。

### 5.2 時間（ADR-0024 §5；`benchmarks/g10/time_tables.py` → `evidence/g10/time_tables.json`）

各組態使用的時脈：

| 組態 | MHz | 類別 | 來源 |
|---|---|---|---|
| B0、B1、B2 | 50 | ROUTED | G8 K1_50 |
| B3 | 50 | ASSUMED | 1.0 SoC + zmmul 沒有路由；ADR-0018 指出它與 C-v1 的關鍵路徑相同 |
| B4 | 100 | SYNTH-OOC | ADR-0027 §6，只有核心，記憶體在外 |
| B5P | 62.5 | ROUTED-OOC | 同上；`fpga/g10_cv32e40p_ooc/synth_cv32e40p.tcl` 有 place/route（2026-12-12 更正標籤） |
| B5 | 45.45 | ROUTED-OOC | 同上 |
| B6、B7、B10 | 76.923 | ROUTED | G8 K4_75 |
| B8、B9 | — | NOT_RUN | SEQ_CERT=1 沒有在 FPGA 上建置 |

B4 和 B5 的時脈只是核心本身的結果，沒有算進記憶體和板上邊界，對它們是偏樂觀的。

主格每個 hop 的 L2 時間（中位數）。B6、B8 從讀取重送視窗前量起，B7、B9、B10 從複製當前 hop 的輸入後量起，都量到類別字。

| 組態 | 共同 50 MHz | 各自時脈 |
|---|---|---|
| B6 | 12,307 µs | 7,999 µs |
| B7 | 391 µs | 254 µs |
| B8 | 12,312 µs | NOT_RUN |
| B9 | 367 µs | NOT_RUN |
| B10 | 360 µs | 234 µs |

speech 串流是 8 kHz（16 kHz 的 WAV 降頻一半，`models/speech_pilot/data.py`），hop 256 是 32 ms（ADR-0024 §3），所以全部組態都能即時處理；B10 在 76.9 MHz 只用掉約 0.73% 的時間預算。（2026-12-12 更正：原寫 16 kHz／16 ms／1.5%，由 Codex 審查指出。）

### 5.3 L4 冷開機（SIM；`benchmarks/g10/l4_cold.py` → `evidence/g10/l4_cold.json`）

定義：從 reset 放開到第一個類別字的 cycle 數。SIM 中模型映像是預先載入的，不計入。sensor 從 reset 起每個 cycle 送一個字，所以 L4 包含填滿第一個視窗的時間。

數值取自每筆紀錄自己的 `soc.log`，以第一個 stamp 的 cycle 加上 `l2[0]`。存證中的 894 筆 OK 的 2.0 紀錄（B6–B10）都有對應的 OUT 字，0 筆不符。現行程式核對該 cycle 是否對應到 F3、F2 和 K 個 logit 字後的類別字（索引 K+2）。

主格的結果：

| B6 | B7 | B8 | B9 | B10 |
|---|---|---|---|---|
| 25,784 | 25,878 | 427,044 | 426,507 | **25,150** |

- B6 的第一個 hop 只對已經進來的歷史做完整重算，所以不能代表它的穩態成本（穩態約 615,330 cycle）。
- B8 和 B9 多了約 40 萬 cycle：CERT_HEAD 韌體在開機時經由 cert port 載入憑證表（`runtime/fw2/fv2_main.c:15`）。這是憑證方案除了 R02 之外的另一項成本。

### 5.4 文獻層（E49；只做定性比較，不跨製程比數字）

對照的是 `docs/research/RELATED_WORK.md`（E04 已讀全文）：
- **狀態重用本身是前人做過的。** 軟體有 StreamiNNC、TinyDéjàVu、ACCO、Rybakov；硬體有 SOMA（FIFO 加硬體計數器）和 TCN-CUTIE（GF22 矽）。R01 的 34.5× 是本平台的 L2 結果（B6 從讀取重送視窗前量起，B10 從複製當前 hop 的輸入後量起，兩者都量到類別字）。
- **R03 的 1.10× 與這個結論一致：** 相對於同一顆引擎上的軟體狀態管理，硬體狀態引擎只多一點點。
- **以上界提早停止也是前人做過的。** 有 TA、WAND、Partial-Sum-Bound ET；R02 的負面結果是在本平台上的量測。
- **Fault-V 剩下的區別**仍是 E04 的結論：可檢查的狀態有效性（epoch／invalidation、Theorem R），加上每個 hop 的輸出都和完整重算比對過的證據（非憑證 hop 比對全部 logit 與類別；B8/B9 憑證成功的 hop 只輸出類別，logit 是佔位字，所以只比對類別）。本次 1,356 筆紀錄全部 exact，正是這一點的量測。
- 文獻的數字來自不同製程、不同模型，本報告不和它們做數值比較。

### 5.5 板上量測（BOARD_MEASURED；ADR-0024 §8；`evidence/g10/board/20261212T102658Z/`）

2026-12-12 由 owner 在 PYNQ-Z2 上執行（互動輸入密碼，沒有 agent 金鑰）。bitstream 是 K4_50（sha256 d2ac044e…，fclk0 50.0 MHz），主格 `kws10_primary_flat`、hop 256、30 位測試說話者，每位說話者重新重置並開機。工具：`benchmarks/g10/board/`（f09fb96），bundle：f90b429。

| 組態 | 精確（獨立 oracle 重算） | 板上 L2 = 凍結 SIM L2 | warm L2 中位數 |
|---|---|---|---|
| B10 | 13,312/13,312 hop | **13,312/13,312 hop，逐 cycle 相同** | 17,982 cycle（359.6 µs） |
| B7 | 13,312/13,312 hop | **13,312/13,312 hop，逐 cycle 相同** | 19,556 cycle |
| B6 | 13,312/13,312 hop | 不比較：B6 在讀重送窗口前就打時間戳，L2 包含等 Python 主機送資料的時間（中位數 766,495 cycle），依登錄只驗證精確 | — |

- **B7/B10（板上，配對 bootstrap）：1.096×，95% CI [1.093, 1.101]**，30/30 位說話者。板上與 SIM 的 B7、B10 都從複製當前 hop 的輸入後量到類別字。和 SIM 的判定完全相同，所以 R03 在板上同樣是 NOT_SUPPORTED。
- CRC、字數、輸入消耗、cycle 計數器都由 verifier 檢查；三個組態的 verdict 都是 PASS。
- **獨立重算（ecosystem，2026-12-12，fb966dc，收據 k8-g10-board-audit-20261212T145559Z-e9875c7f）：** 只讀 76ef32f 的 git 物件，不用這邊的 verifier、verified.json 和 pair_B7_B10.json。用自己的 NumPy oracle 從 held-out WAV 重建：三個組態都是 13,312/13,312 hop 精確；B10、B7 板上 L2 和 SIM 逐 hop 相等；B7/B10 中位數和 CI 和這邊的結果位元相同。15 個 mutant 全部抓到，0 個存活。
- 限制：B6 的收據是在 wrapper 取回步驟斷線後由 owner 手動 scp 取回（板上 exit 0，收據 13,345 行，SHA256SUMS 有記錄）；板子的系統時鐘沒有校時（顯示 2026-09-26），時間以 PC 為準。

## 6. 驗收列更新

| ID | 狀態 | 理由 |
|---|---|---|
| R01 | PASS（SUPPORTED） | §2 |
| R02 | NOT_SUPPORTED | 預先登錄的負面結果 |
| R03 | NOT_SUPPORTED | 預先登錄的負面結果 |
| R04 | NOT_SUPPORTED | 利用率 89.9% 成立；相同資源下的 Pareto 不成立（§5.1） |
| R05 | PASS（SUPPORTED） | §2 |
| E46 | PASS（SIM + BOARD_MEASURED） | `summary.json` 列出執行狀態計數、配對結果及暖身後的 L2 尾端統計。逐 hop 的憑證及 fallback 旗標在原始紀錄，摘要未分別統計其 L2 尾端。未收集的開銷指標見 §7，B10/B7/B6 主格板上量測見 §5.5。 |
| E47 | PASS（SIM） | 凍結分析排除前 3 個 warm-up hop，列出主格 30 組配對的 L2 比值統計、bootstrap CI、配對總數及失敗或缺漏的單位。摘要也列出由 L0 算出的主格 R04 利用率。L1 未收集，L3 留在原始紀錄，冷開機 L4 另見 §5.3。 |
| E48 | PASS | 沒有用 test 調整（G1 凍結 manifest 先於 test）；準確率、F1、混淆矩陣見 §4；類別一致 1,356/1,356 |
| E49 | PASS | cycle 與時間比見 §3、§5.1–5.2，定性文獻比較見 §5.4。2026-12-17 補上同製程同面積層（`asic/e49/E49_EQUAL_AREA.md`）：每單位邏輯面積的幾何平均 H2 對 B4/B5P/B5 為 10.4×/2.89×/1.77×，但 GAP 模型小 hop 有幾格輸給 CV32E40P（最低 0.52×）。面積是合成面積，外部核心沒做 P&R。 |
| E11 | PASS | B4 和 B5 在共同工作負載上都精確；合成證據在 ADR-0027 §6 |

## 7. 尚未完成

1. ~~板上量測~~：2026-12-12 完成（§5.5）。只量了主格（B10、B7、B6）；其他 cell 仍只有 SIM。
2. E49 缺的是同面積比較：需要 B4/B5 包成 SoC 後的路由結果，或 ASIC 面積。可以在 G11 和 ASIC 階段補。
3. **登錄了但沒有收集的指標（ADR-0024 §5，記錄為 G10 的不足，2026-12-12 由 ecosystem 指出）：**
   - L1（每個 kernel／entry job 的 cycle 數）、各記憶體區的讀寫 byte 數、stack 塗色（stack painting）量到的 stack 高水位，都沒有寫進凍結紀錄；soc.log 也只有輸出值，不重跑就無法取得。
   - 峰值 SRAM 只有**編譯器規劃值**這一半：每筆紀錄的 `budget` 欄位（例如主格 B10 為 DMEM 14,336／16,384 B、scratchpad 2,640／4,096 B、模型合計 16,976／18,432 B；2026-12-12 更正，原誤寫 3,600 與 17,936，由 Codex E50 審查指出）。實測的 stack 高水位沒有。
   - 若要補，只能另做一次標示為「補充、非凍結」的 SIM 量測（加計數器和 stack 塗色），不能改變任何 R01–R05 判定。
4. f9 沒有 held-out test 準確率（§4 表格：前導領域，沒有做 test 評估）。

G10 狀態：**PASS WITH DOCUMENTED SHORTFALLS**（ADR-0030）。所有預先登錄的判定已經依凍結程式得出：R01、R05 成立；R02、R03、R04 不成立，作為負面結果完整報告。主格板上量測（§5.5）和 SIM 逐 hop 相同。
