# Wait for a marker line in a file, then run Codex tasks one after another (Codex allows one session at a time).
# Usage: powershell -File codex_queue.ps1 <wait_file> <marker> <task1>,<wt1>,<name1> [<task2>,<wt2>,<name2> ...]
param([string]$WaitFile, [string]$Marker, [Parameter(ValueFromRemainingArguments=$true)][string[]]$Jobs)
while (-not ((Test-Path $WaitFile) -and (Select-String -Path $WaitFile -Pattern $Marker -SimpleMatch -Quiet))) { Start-Sleep -Seconds 120 }
$h = 'E:\Codex\Fault_V2_Diamond\fault-v\v2\docs\handoff'
foreach ($j in $Jobs) { $t, $w, $n = $j.Split(','); & powershell -NoProfile -ExecutionPolicy Bypass -File "$h\codex_run.ps1" -Task $t -Worktree $w -Name $n }
"QUEUE_DONE"
