# Simulate fv2_dot_engine on the sky130 SRAM behavioural model in Vivado xsim.
param([string]$VivadoBin='D:\Xilinx\Vivado\2022.2\bin')
$ErrorActionPreference='Stop'
$here=$PSScriptRoot; $mac=Join-Path $here '..\..\..\final\design\macros\model.v'
$work=Join-Path $here 'sim'; New-Item -ItemType Directory -Force $work | Out-Null; Push-Location $work
try {
  & "$VivadoBin\xvlog.bat" --sv "$here\..\..\rtl\feed\fv2_dot_engine.sv" $mac "$here\tb_dot_engine.sv" | Out-File xvlog.out
  if($LASTEXITCODE -ne 0){Get-Content xvlog.out | Select-String 'ERROR'; throw 'compile failed'}
  & "$VivadoBin\xelab.bat" tb_dot_engine -s tb_dot_engine --debug off | Out-File xelab.out
  if($LASTEXITCODE -ne 0){Get-Content xelab.out | Select-String 'ERROR'; throw 'elab failed'}
  if(Test-Path "..\engine.log"){Remove-Item "..\engine.log"}
  & "$VivadoBin\xsim.bat" tb_dot_engine -runall -log "..\engine.log" | Out-Null
} finally { Pop-Location }
Select-String -Path "$here\engine.log" -Pattern 'RESULT|MISMATCH|DONE|Fatal|ERROR' | ForEach-Object { $_.Line }
