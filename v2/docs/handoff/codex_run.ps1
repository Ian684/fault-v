# Generic Codex runner: powershell -File codex_run.ps1 <task.txt> <worktree> <name>
# Output: E:\Codex\Fault_V2_Diamond\codex_runs\<name>_out.md and logs. Retries on failure (usage limit) up to 4 times, 15 min apart.
param([string]$Task, [string]$Worktree, [string]$Name)
$c = Join-Path (Get-AppxPackage OpenAI.Codex).InstallLocation 'app\resources\codex.exe'
$d = 'E:\Codex\Fault_V2_Diamond\codex_runs'; New-Item -ItemType Directory -Force $d | Out-Null
for ($i = 1; $i -le 4; $i++) {
  Get-Content $Task -Raw | & $c exec -m gpt-6.3-astra -c model_reasoning_effort="medium" -s workspace-write -C $Worktree -o "$d\${Name}_out.md" - *> "$d\${Name}_log_$i.txt"
  "$Name try $i exit $LASTEXITCODE"
  if ($LASTEXITCODE -eq 0 -and (Get-Item "$d\${Name}_out.md" -ErrorAction SilentlyContinue).Length -gt 0) { break }
  Start-Sleep -Seconds 900
}
"DONE $Name"
