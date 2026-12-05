# G8: 1.0 regression suite (run_xsim, run_regression, run_priority) on one soc2 copy. Usage: run_g8_regress.ps1 <soc2|soc2r>
param([string]$Which)
$viv = 'D:\Xilinx\Vivado\2022.2\bin'
Set-Location $PSScriptRoot
foreach ($s in 'run_xsim.ps1','run_regression.ps1','run_priority.ps1') {
    $o = "${Which}_$s.out"
    powershell -NoProfile -ExecutionPolicy Bypass -File "design_${Which}_copy\$s" -VivadoBin $viv *> $o
    "$s exit=$LASTEXITCODE" | Add-Content "${Which}_g8_summary.txt"
}
