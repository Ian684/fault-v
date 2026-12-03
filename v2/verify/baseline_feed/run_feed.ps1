# Run the Fault-V 1.0 feed baseline in Vivado xsim for DMEM response delays 1 and 2. Original RTL is read-only input.
param([string]$VivadoBin='D:\Xilinx\Vivado\2022.2\bin')
$ErrorActionPreference='Stop'
$here=$PSScriptRoot; $rtl=Join-Path $here '..\..\..\final\design\rtl'; $mac=Join-Path $here '..\..\..\final\design\macros\model.v'
$work=Join-Path $here 'sim'; New-Item -ItemType Directory -Force $work | Out-Null; Push-Location $work
try {
  $files=@("$rtl\fault_v_pkg.sv","$rtl\a_stream_pkg.sv","$rtl\fault_v_job_regs.sv","$rtl\fault_v_dot_pipeline.sv","$rtl\custom_exec.sv","$rtl\fault_v_accelerator.sv","$rtl\fault_v_dma.sv","$rtl\fault_v_mem_arbiter.sv","$rtl\fault_v_memory.sv",$mac,"$here\tb_feed_baseline.sv","$here\tb_wrappers.sv")
  & "$VivadoBin\xvlog.bat" --sv @files | Out-File xvlog.out
  if($LASTEXITCODE -ne 0){Get-Content xvlog.out | Select-String 'ERROR'; throw 'compile failed'}
  foreach($d in 1,2){
    & "$VivadoBin\xelab.bat" "tb_d$d" -s "feed_d$d" --debug off | Out-File "xelab_d$d.out"
    if($LASTEXITCODE -ne 0){Get-Content "xelab_d$d.out" | Select-String 'ERROR'; throw 'elab failed'}
    & "$VivadoBin\xsim.bat" "feed_d$d" -runall -log "..\feed_d$d.log" | Out-Null
  }
} finally { Pop-Location }
Select-String -Path "$here\feed_d*.log" -Pattern 'RESULT|MISMATCH|DONE|Fatal|ERROR' | ForEach-Object { $_.Line }
