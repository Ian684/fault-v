# Negative controls: every mutant must FAIL. e3 mutates the TB's port arbitration (write ignores A-read collisions).
param([string]$VivadoBin='D:\Xilinx\Vivado\2022.2\bin')
$here=$PSScriptRoot; $mac=Join-Path $here '..\..\..\final\design\macros\model.v'; $rtl="$here\..\..\rtl\feed\fv2_dot_engine.sv"
$cases=@(@("$here\mutants\e1_last_flag.sv","$here\tb_dot_engine.sv"),@("$here\mutants\e2_bias_drop.sv","$here\tb_dot_engine.sv"),@($rtl,"$here\mutants\tb_e3_port_collision.sv"),@("$here\mutants\e4_unsigned_b.sv","$here\tb_dot_engine.sv"))
$work=Join-Path $here 'sim_mut'; New-Item -ItemType Directory -Force $work | Out-Null; Push-Location $work
try { $n=0; foreach($c in $cases){ $n++
  & "$VivadoBin\xvlog.bat" --sv $c[0] $mac $c[1] | Out-Null
  & "$VivadoBin\xelab.bat" tb_dot_engine -s "m$n" --debug off | Out-Null
  & "$VivadoBin\xsim.bat" "m$n" -runall -log "m$n.log" | Out-Null
  $r = Select-String -Path "m$n.log" -Pattern 'DONE' | ForEach-Object Line
  "mutant $n ($([IO.Path]::GetFileName($c[0])) / $([IO.Path]::GetFileName($c[1]))): $r" } } finally { Pop-Location }
