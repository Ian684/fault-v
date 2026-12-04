# G4: run fv2_dot_engine2 on generated job sets. Usage: run_engine2.ps1 [-Rtl <engine sv>] [-Tag <log suffix>]
param([string]$Rtl = "..\..\rtl\feed\fv2_dot_engine2.sv", [string]$Tag = "")
$ErrorActionPreference = 'Stop'
$viv = 'D:\Xilinx\Vivado\2022.2\bin'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force sim | Out-Null
Push-Location sim
& "$viv\xvlog.bat" --sv (Resolve-Path (Join-Path $PSScriptRoot $Rtl)) ..\tb_engine2.sv | Out-Null
if ($LASTEXITCODE) { Pop-Location; throw 'xvlog' }
foreach ($p in 1, 4) {
    & "$viv\xelab.bat" "tb_e2_p$p" -s "tb_e2_p$p" --debug off | Out-Null
    if ($LASTEXITCODE) { Pop-Location; throw "xelab $p" }
    foreach ($set in 'sp', 'f9', 'ext') {
        "../work_${set}_p$p" | Set-Content tb_args.txt
        $log = "..\engine2_${set}_p$p$Tag.log"
        & "$viv\xsim.bat" "tb_e2_p$p" -runall -log $log | Out-Null
        $last = Select-String -Path $log -Pattern '^(ALL|FAILED)' | Select-Object -Last 1
        "P=$p $set : $($last.Line)"
    }
}
Pop-Location
