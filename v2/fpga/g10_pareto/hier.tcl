# Usage: vivado -mode batch -source hier.tcl -tclargs <routed.dcp> <out.rpt>
open_checkpoint [lindex $argv 0]
report_utilization -hierarchical -hierarchical_depth 12 -file [lindex $argv 1]
