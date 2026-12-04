# G4: negative controls for fv2_dot_engine2; every mutant must FAIL at least one job set (P=1 or P=4).
# A mutant that does not build is reported as BUILD_ERROR (not counted as killed).
Set-Location $PSScriptRoot
$out = @()
foreach ($m in Get-ChildItem mutants\*.sv) {
    try {
        $r = & .\run_engine2.ps1 -Rtl ("mutants\" + $m.Name) -Tag ("_" + $m.BaseName) 2>&1 | Out-String
        $killed = $r -match 'FAILED'
        $out += "$($m.BaseName) killed=$killed :: " + (($r -split "`n" | Where-Object { $_ -match 'FAILED' }) -join ' | ')
    } catch {
        $out += "$($m.BaseName) BUILD_ERROR :: $_"
    }
}
$out | Set-Content mutants_result.txt
$out
