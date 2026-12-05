# G6 (E31): exhaustive reduced-domain check of fv2_cert_unit (pair, class) and two pair mutants (must FAIL).
Set-Location $PSScriptRoot
$viv = 'D:\Xilinx\Vivado\2022.2\bin'
$runs = @(@('fv2_cert_unit.sv', 'tb_exh_s0', 'pair'), @('fv2_cert_unit.sv', 'tb_exh_s1', 'class'),
          @('mut_nonstrict.sv', 'tb_exh_s0', 'mut_nonstrict'), @('mut_norelease.sv', 'tb_exh_s0', 'mut_norelease'))
$out = @()
foreach ($r in $runs) {
    $w = "work_$($r[2])"; New-Item -ItemType Directory -Force $w | Out-Null; Push-Location $w
    $src = if ($r[0] -eq 'fv2_cert_unit.sv') { '..\..\..\rtl\bounds\fv2_cert_unit.sv' } else { "..\..\formal\cert\$($r[0])" }
    & "$viv\xvlog.bat" --sv $src ..\tb_cert_exh.sv | Out-Null
    & "$viv\xelab.bat" $r[1] -s $r[1] --debug off | Out-Null
    & "$viv\xsim.bat" $r[1] -runall -log exh.log | Out-Null
    $out += "$($r[2]) : " + ((Select-String -Path exh.log -Pattern '^(ALL|FAILED)') | Select-Object -Last 1).Line + ' | ' + ((Select-String -Path exh.log -Pattern '^DOMAIN') | Select-Object -Last 1).Line
    Pop-Location
}
$out | Set-Content exh_result.txt
$out
