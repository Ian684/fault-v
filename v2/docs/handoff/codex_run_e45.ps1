# Run the E45 Codex task (gate-level simulation -> SAIF). Output: E:\Codex\Fault_V2_Diamond\codex_runs\
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File E:\Codex\Fault_V2_Diamond\fault-v\v2\docs\handoff\codex_run_e45.ps1
$c = Join-Path (Get-AppxPackage OpenAI.Codex).InstallLocation 'app\resources\codex.exe'
$d = 'E:\Codex\Fault_V2_Diamond\codex_runs'; New-Item -ItemType Directory -Force $d | Out-Null
$task = 'E:\Codex\Fault_V2_Diamond\fault-v\v2\docs\handoff\codex_task_e45.txt'
for ($i = 1; $i -le 4; $i++) {
  Get-Content $task -Raw | & $c exec -m gpt-6.3-astra -c model_reasoning_effort="medium" -s workspace-write -C 'E:\Codex\Fault_V2_Diamond\wt-e45' -o "$d\codex_e45_out.md" - *> "$d\codex_e45_log_$i.txt"
  "e45 try $i exit $LASTEXITCODE"
  if ($LASTEXITCODE -eq 0 -and (Get-Item "$d\codex_e45_out.md" -ErrorAction SilentlyContinue).Length -gt 0) { break }
  Start-Sleep -Seconds 900   # usage limit or connection error: wait and retry
}
"DONE"
