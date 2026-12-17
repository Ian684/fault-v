# Start Codex jobs at a given local time (HH:mm), one after another. Usage: codex_queue_at.ps1 <HH:mm> <task,wt,name> ...
param([string]$At, [Parameter(ValueFromRemainingArguments=$true)][string[]]$Jobs)
$t = [datetime]::ParseExact($At, 'HH:mm', $null); while ((Get-Date) -lt $t) { Start-Sleep -Seconds 60 }
$h = 'E:\Codex\Fault_V2_Diamond\fault-v\v2\docs\handoff'
foreach ($j in $Jobs) { $tk, $w, $n = $j.Split(','); & powershell -NoProfile -ExecutionPolicy Bypass -File "$h\codex_run.ps1" -Task $tk -Worktree $w -Name $n }
"QUEUE_DONE"
