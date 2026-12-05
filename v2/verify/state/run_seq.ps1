# G5: run fv2_seq stream scripts. Usage: run_seq.ps1 -Sets "sp_p1","f9_p4","f9_p1_w9" [-Rtl <seq sv>] [-Tag suffix]
# A set name <model>_p<P>[_w<W>] selects the testbench top tb_seq_p<P>[_w<W>] (W defaults to 10).
param([string[]]$Sets = @(), [string]$Rtl = "..\..\rtl\state\fv2_seq.sv", [string]$Tag = "")
$ErrorActionPreference = 'Stop'
$viv = 'D:\Xilinx\Vivado\2022.2\bin'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force sim | Out-Null
Push-Location sim
& "$viv\xvlog.bat" --sv ..\..\..\rtl\feed\fv2_dot_engine2.sv ..\..\..\rtl\state\fv2_ring_chk.sv ..\..\..\rtl\bounds\fv2_cert_unit.sv (Resolve-Path (Join-Path $PSScriptRoot $Rtl)) ..\tb_seq.sv | Out-Null
if ($LASTEXITCODE) { Pop-Location; throw 'xvlog' }
foreach ($top in 'tb_seq_p1', 'tb_seq_p4', 'tb_seq_p1_w9', 'tb_seq_p1_w16', 'tb_seq_p1_c1', 'tb_seq_p4_c1', 'tb_seq_p1_nc') {
    & "$viv\xelab.bat" $top -s $top --debug off | Out-Null
    if ($LASTEXITCODE) { Pop-Location; throw "xelab $top" }
}
foreach ($set in $Sets) {
    $top = "tb_seq_" + ($set -replace '^[a-z0-9]+_', '')
    "../work_$set" | Set-Content tb_args.txt
    $log = "..\seq_$set$Tag.log"
    & "$viv\xsim.bat" $top -runall -log $log | Out-Null
    $last = Select-String -Path $log -Pattern '^(ALL|FAILED)' | Select-Object -Last 1
    "$set : $($last.Line)"
}
Pop-Location
