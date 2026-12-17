# 下一個 session 的起手資料（2026-12-17 寫）

## 貼給新 session 的提示詞

```
接續 Fault-V 2.0（E:\Codex\Fault_V2_Diamond\fault-v，分支 research/fault-v2-diamond，只在本機，絕對不要 push）。
先依序讀：v2/CLAUDE.md、v2/docs/handoff/NEXT_SESSION.md、v2/CODEX_HANDOFF.md 最後的 "Update 2026-12-17" 各段、
v2/STATUS.md、v2/docs/acceptance/ACCEPTANCE.csv。用繁體中文、白話回我，每次回覆最後加【影響 ecosystem】一行。
這一輪的工作：
1. 完成 E45：跑 v2/docs/handoff/codex_run_e45.ps1（Codex gpt-6.3-astra 中，背景執行），驗收它的閘級模擬
   （輸出字要和 RTL C08 完全一致），再把 SAIF 讀進 v2/asic/h2/signoff/power/power_sweep_h2.tcl 算功耗，填 E45。
2. 做完後列出還剩什麼（範圍：驗收矩陣 + PRESILICON_PLAN P1–P9 + Codex 審查未處理項，不含比賽任務）。
照你的建議順序做，能交給 Codex 的盡量交給 Codex（每個任務一個 worktree，驗收後才合併）。
```

## 目前狀態
- 驗收：E 50 PASS / 1 PARTIAL（E45）/ 1 WAIVED（E07）/ 4 NOT_RUN（E52、E53 比賽；E54、E56 最終）；
  R 2 PASS / 4 NOT_SUPPORTED / 2 NOT_RUN（R06、R08）。
- G9 H2 已簽核（so2）。H2T-0 已合併；規格 h2t_arch v0.3.3（§2 七種例外，擁有者已決定）。
- 本機候選版 2.0.0-rc1：E:\Codex\Fault_V2_Diamond\release\2.0.0-rc1（未發佈）。LICENSE 用 MIT（擁有者交給我決定）。
- 開發板存取已在 2026-12-13 移除（owner_revoke.sh），新 session 不要假設有板子權限。

## E45 要用的東西
- **先確認舊佇列有沒有還在跑**（舊 session 在背景開過一份，輸出在
  C:\Users\anton\AppData\Local\Temp\claude\s\654528758631\scratchpad\codex_e45_out.md）：
  `Get-Process codex -ErrorAction SilentlyContinue`。還在跑就等它，不要再開第二個（Codex 一次只能一個）；
  已經有 codex_e45_out.md 就直接驗收它。
- 任務說明：`v2/docs/handoff/codex_task_e45.txt`；執行：`v2/docs/handoff/codex_run_e45.ps1`。
- worktree：E:\Codex\Fault_V2_Diamond\wt-e45（分支 codex/e45，sparse checkout）。
- 模擬輸入（repo 外，唯讀）：E:\Codex\Fault_V2_Diamond\gls_inputs_so2（最終 netlist da1173e0…、cell 模型、SRAM 模型、SHA256SUMS）。
- Codex 輸出：E:\Codex\Fault_V2_Diamond\codex_runs\codex_e45_out.md 與 log。
- 功耗腳本：`v2/asic/h2/signoff/power/run_power_h2.sh p860x590k5r so2`（WSL）；加 `read_saif -scope tb_gls/dut <saif>`。
- 現在的 E45 數字（預設切換率）：40.6 mW，SRAM 62%；40 MHz 過（+0.90 ns），50 MHz 不過（−2.11 ns）。

## 常用規則（細節在 v2/CLAUDE.md 與 CODEX_HANDOFF.md）
- WSL：`wsl -d Ubuntu-D -- bash <腳本>`，複雜指令先寫成腳本檔（PowerShell 會吃掉 `$`）；WSL 約 15 GB，8 GB 的工作一次一個。
- Python：E:/Codex/Fault_V2_Diamond/venv/Scripts/python.exe。
- Codex：Store 版 CLI，`(Get-AppxPackage OpenAI.Codex).InstallLocation\app\resources\codex.exe`，一次只能跑一個 session
  （同時開第二個會 "workspace routing discovery failed"）；建 worktree 用 sparse checkout（完整 checkout 超過 20 分鐘），
  pattern 用 `printf ... | MSYS_NO_PATHCONV=1 git sparse-checkout set --no-cone --stdin`。
- 提交前檢查釘選路徑（v2/CLAUDE.md），commit 結尾 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- 要問擁有者：push、sudo、開發板、資格、不可逆操作、降低門檻、下載、付費、例外。
- 證據雜湊不要改來過檢查；舊版本用 `path@commit`，無法重現的標 `[historic: unverifiable]` 並重跑。
- 打包用 `git -c core.autocrlf=false archive`（v2/RUNBOOK.md）。
- ecosystem session：「Fault-v-ecosystem 閱讀」，用 ListAgents 找現在的位址；碰到釘選路徑或規格變更要寄影響說明。
