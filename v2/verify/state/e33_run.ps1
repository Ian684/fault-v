# G7 (E33): run every registered E33 set on the final RTL, then count (e33_campaign.py count -> evidence/g7/e33_counts.json)
Set-Location $PSScriptRoot
$sets = & E:\Codex\Fault_V2_Diamond\venv\Scripts\python.exe -c "import e33_campaign as e; print(' '.join(s[0] for s in e.SETS))"
& .\run_seq.ps1 -Sets ($sets -split ' ')
& E:\Codex\Fault_V2_Diamond\venv\Scripts\python.exe e33_campaign.py count
