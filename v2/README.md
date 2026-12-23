# Fault-V 2.0

2.0 的全部內容都在這個資料夾。它不改動 1.0 的 `final/`、`demo/` 和 `history/`；專案介紹和主要結果在[首頁](../README.md)。

**沒有做出晶片，也沒有任何矽晶量測。**

## 先看這些

| 想知道 | 文件 |
|---|---|
| 做到什麼、沒做到什麼 | [FINAL_REPORT.md](FINAL_REPORT.md) |
| 每個數字的證據，以及能怎麼說 | [docs/CLAIM_EVIDENCE_MAP.md](docs/CLAIM_EVIDENCE_MAP.md) |
| 限制 | [docs/datasheet/LIMITS.md](docs/datasheet/LIMITS.md) |
| 目前狀態、驗收表 | [STATUS.md](STATUS.md)、[docs/acceptance/ACCEPTANCE.csv](docs/acceptance/ACCEPTANCE.csv) |
| 版本變更 | [CHANGELOG.md](CHANGELOG.md) |
| 怎麼檢查和重做 | [RUNBOOK.md](RUNBOOK.md) |
| 授權例外 | [NOTICE.md](NOTICE.md) |

## 各階段報告

報告保留完成當時的內容。裡面寫的「只存在本地，沒有推送」是當時的狀態，2.0.0 在 2026-12-23 公開。

| 報告 | 主題 |
|---|---|
| [G00](G00_REPORT.md)、[G01](G01_REPORT.md) | 研究方向、資料集、模型 |
| [G02](G02_REPORT.md)、[G03](G03_REPORT.md) | 1.0 的效能剖析與記憶體供料、CPU 架構與指令集驗證 |
| [G04](G04_REPORT.md)、[G05](G05_REPORT.md)、[G06](G06_REPORT.md) | CPU 管線化與運算引擎、硬體串流狀態、提前結束的保證 |
| [G07](G07_REPORT.md)、[G08](G08_REPORT.md) | 完整 SoC 與韌體、FPGA |
| [G09](G09_REPORT.md) | H2 版圖 |
| [G10](G10_REPORT.md)、[G10b](benchmarks/g10b/G10B_REPORT.md) | 事先登錄的正式測試、心電圖測試 |

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `rtl/` | 硬體原始碼。`v1_zmmul*/` 是從 1.0 延伸的核心，`h2t/` 是加上 M／U 模式、記憶體保護和中斷的核心，`feed/` 是 DOT4 引擎，`state/` 是串流排程器，`soc/` 是整顆 SoC |
| `runtime/` | 韌體。`fw2/` 是正式版本 |
| `tools/` | 模型編譯器 `fv2c.py` |
| `spec/`、`contracts/` | 介面、數值規則、正確性證明；FPGA 硬體目標檔 |
| `reference/` | 比對用的獨立整段重算程式和指令集模擬器 |
| `models/` | 訓練好的模型和訓練程式 |
| `verify/` | 模擬、形式驗證、板上測試程式 |
| `benchmarks/` | 正式測試的登錄、執行和分析 |
| `fpga/` | PYNQ-Z2 建置 |
| `asic/` | `h2/` 和 `h2c/` 的合成、佈局繞線、簽核流程，以及其他版圖實驗 |
| `bringup/`、`board/` | 開機測試程式和電路板草稿；沒有做板 |
| `docs/` | 資料表、設計決策（ADR）、審查紀錄 |
| `evidence/` | 執行的收據和雜湊，索引在 [evidence/INDEX.md](evidence/INDEX.md)，沒過的執行也保留。早期試跑和部分大型原始資料沒有放進 repo，文件裡只有名稱 |
