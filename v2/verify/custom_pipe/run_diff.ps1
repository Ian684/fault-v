# G4: pipelined custom_exec vs 1.0 custom_exec differential (xsim). Usage: run_diff.ps1 [dut_rtl_dir]
param([string]$Dut = "..\..\rtl\v1_zmmul_p")
$ErrorActionPreference = 'Stop'
$viv = 'D:\Xilinx\Vivado\2022.2\bin'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force work | Out-Null
(Get-Content ..\..\rtl\v1_zmmul\custom_exec.sv) -replace 'module custom_exec\(', 'module custom_exec_ref(' -replace 'module fault_v_mul16', 'module fault_v_mul16_ref' -replace 'fault_v_mul16 u_multiplier', 'fault_v_mul16_ref u_multiplier' | Set-Content work\custom_exec_ref.sv
Push-Location work
& "$viv\xvlog.bat" --sv ..\..\..\rtl\v1_zmmul\fault_v_pkg.sv (Join-Path $PSScriptRoot "$Dut\custom_exec.sv") custom_exec_ref.sv ..\tb_custom_diff.sv | Out-Null
if ($LASTEXITCODE) { throw 'xvlog' }
& "$viv\xelab.bat" tb_custom_diff -s tb_custom_diff --debug off | Out-Null
if ($LASTEXITCODE) { throw 'xelab' }
& "$viv\xsim.bat" tb_custom_diff -runall -log diff.log | Out-Null
Pop-Location
Select-String -Path work\diff.log -Pattern 'ALL |FAILED|ERROR' | Select-Object -First 6 | ForEach-Object { $_.Line }
