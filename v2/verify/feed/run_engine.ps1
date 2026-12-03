# Simulate fv2_dot_engine (M2 dual-port and M1 single-port modes) on the sky130 SRAM behavioural model in Vivado xsim.
param([string]$VivadoBin='D:\Xilinx\Vivado\2022.2\bin')
$ErrorActionPreference='Stop'
$here=$PSScriptRoot; $mac=Join-Path $here '..\..\..\final\design\macros\model.v'
$work=Join-Path $here 'sim'; New-Item -ItemType Directory -Force $work | Out-Null; Push-Location $work
try {
  & "$VivadoBin\xvlog.bat" --sv "$here\..\..\rtl\feed\fv2_dot_engine.sv" $mac "$here\tb_dot_engine.sv" | Out-File xvlog.out
  if($LASTEXITCODE -ne 0){Get-Content xvlog.out | Select-String 'ERROR'; throw 'compile failed'}
  foreach($t in 'tb_m2','tb_m1'){
    & "$VivadoBin\xelab.bat" $t -s $t --debug off | Out-File "xelab_$t.out"
    if($LASTEXITCODE -ne 0){Get-Content "xelab_$t.out" | Select-String 'ERROR'; throw "elab failed $t"}
    if(Test-Path "..\engine_$t.log"){Remove-Item "..\engine_$t.log"}
    & "$VivadoBin\xsim.bat" $t -runall -log "..\engine_$t.log" | Out-Null
  }
} finally { Pop-Location }
Select-String -Path "$here\engine_tb_m*.log" -Pattern 'RESULT|MISMATCH|DONE|Fatal|ERROR' | ForEach-Object { $_.Line }
