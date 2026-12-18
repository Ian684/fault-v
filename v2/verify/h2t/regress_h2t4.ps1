# H2T-4 full simulation regression (H2T-3 list + core4; receipts named h2t4_* via H2T_STAGE) on the committed RTL (one run per suite; every run writes its own receipt).
# From the repo root: powershell -File v2/verify/h2t/regress_h2t4.ps1   Summary: <first receipt dir's parent>/../regress lines.
$env:H2T_STAGE = 'h2t4'; $py = '../venv/Scripts/python.exe'; $h = 'v2/verify/h2t'
$runs = @(
  @("$h/core4.py"), @("$h/core3.py"), @("$h/core2.py"), @("$h/core.py"), @("$h/div.py", '200000'), @("$h/pmp.py", '50000'),
  @("$h/run.py", 'directed'), @("$h/run.py", 'soc'), @("$h/run.py", 'cert'),
  @("$h/legacy.py"), @("$h/jobs.py"), @("$h/suites.py", 'isa'),
  @("$h/suites.py", 'fw', 'verilator'), @("$h/suites.py", 'fw', 'verilator', 'g1_flat'),
  @("$h/suites.py", 'fw', 'verilator', 'g1_gap'), @("$h/suites.py", 'arch'), @("$h/suites.py", 'arch', 'split')
)
foreach ($r in $runs) {
  $t0 = Get-Date
  $out = & $py -B @r 2>&1 | Out-String
  $rc = $LASTEXITCODE
  $dir = ($out -split "`r?`n" | Where-Object { $_ -match 'evidence\\runs\\' } | Select-Object -First 1)
  "REGRESS rc=$rc secs=$([int]((Get-Date)-$t0).TotalSeconds) cmd=$($r -join ' ') receipt=$dir"
  ($out -split "`r?`n" | Select-Object -Last 4) -join ' | '
}
