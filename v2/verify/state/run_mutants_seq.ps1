# G5: negative controls for fv2_seq; each mutant must FAIL at least one stream set.
Set-Location $PSScriptRoot
$out = @()
foreach ($m in Get-ChildItem mutants\*.sv) {
    try {
        $r = & .\run_seq.ps1 -Sets sp_p1, f9_p1, f9_p1_w9, cd40000_p1, cs_p1 -Rtl ("mutants\" + $m.Name) -Tag ("_" + $m.BaseName) 2>&1 | Out-String
        $killed = $r -match 'FAILED'
        $out += "$($m.BaseName) killed=$killed :: " + (($r -split "`n" | Where-Object { $_ -match ' : ' }) -join ' | ')
    } catch { $out += "$($m.BaseName) BUILD_ERROR :: $_" }
}
$out | Set-Content mutants_seq_result.txt
$out
