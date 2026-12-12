# G10 上板步驟（給 owner）

這次在 PYNQ-Z2 上用 K4_50 bitstream（50 MHz），跑 B10、B7、B6 三個組態。三個都用主格：`kws10_primary_flat`、hop 256、30 位說話者，總共 13,312 個 hop。

- 密碼全程由你自己輸入。不需要加任何 SSH 金鑰或 sudoers 規則，ecosystem 的 L8 runner 也不用裝。
- 每個組態載入 bitstream 時，會換掉板上目前的 PL 設計。

## 0. 準備

1. 板子開機，用網路線接 PC，跟 G8 那次一樣：板子 IP 是 `192.168.2.99`，帳號 `xilinx`。
2. 在 PC 打開 PowerShell，切到專案資料夾：

```powershell
Set-Location E:\Codex\Fault_V2_Diamond\fault-v
```

3. 先確認連得上，而且板子的 host key 沒變。這一步會要你輸入 SSH 密碼，最後應該印出 `ok`：

```powershell
ssh -o UserKnownHostsFile=history\17_extension_c_streaming\known_hosts -o StrictHostKeyChecking=yes xilinx@192.168.2.99 "echo ok"
```

如果出現 `REMOTE HOST IDENTIFICATION HAS CHANGED` 或 `Host key verification failed`，**先停下來告訴我**，不要接受新的 key。

## 1. 跑三個組態（照順序 B10 → B7 → B6）

每個組態大約會問 3 次密碼：複製檔案時的 SSH 密碼、執行時的 SSH 密碼、sudo 密碼。

```powershell
$out = "v2\evidence\g10\board\$((Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ'))"
```

```powershell
powershell -ExecutionPolicy Bypass -File v2\benchmarks\g10\board\board_run_g10.ps1 -Bundle E:\Codex\Fault_V2_Diamond\data\derived\board\bundles_g10\B10_K4_50_primary -OutDir "$out\B10"
```

```powershell
powershell -ExecutionPolicy Bypass -File v2\benchmarks\g10\board\board_run_g10.ps1 -Bundle E:\Codex\Fault_V2_Diamond\data\derived\board\bundles_g10\B7_K4_50_primary -OutDir "$out\B7"
```

```powershell
powershell -ExecutionPolicy Bypass -File v2\benchmarks\g10\board\board_run_g10.ps1 -Bundle E:\Codex\Fault_V2_Diamond\data\derived\board\bundles_g10\B6_K4_50_primary -OutDir "$out\B6"
```

- 預估時間：B10、B7 各幾分鐘。B6 的串流有 108 MB，要先複製上去，再一個字一個字送進 FIFO，可能要十幾分鐘到半小時。
- 每個跑完會印出 `Receipts: ...\receipts.jsonl`。
- **某一個失敗也不要刪任何東西**，繼續跑下一個，最後全部交給我（失敗的紀錄也要保留）。
- 三個都跑完，前面那行 `$out` 的資料夾路徑告訴我就好。

## 2. 交給我

把 `$out` 的路徑貼給我，例如 `v2\evidence\g10\board\20261213T...Z`。我會在 PC 上用獨立的 oracle 重算每個 hop、比對 CRC，並逐 hop 比較板上 L2 和模擬 L2，再算 B7/B10 的比值。B6 只驗證結果正確，不算比值。接著我把收據路徑和 commit 交給 ecosystem 獨立重算。

## 3. 收尾（可選）

板上的暫存檔都在 `/home/xilinx/fv2_g10/`，用不到可以刪：

```powershell
ssh -o UserKnownHostsFile=history\17_extension_c_streaming\known_hosts xilinx@192.168.2.99 "rm -r ~/fv2_g10"
```

這次沒有加金鑰、也沒有改 sudoers，所以沒有權限要移除。
