set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
set f [open paths.tsv w]
foreach p [get_timing_paths -delay_type max -max_paths 100000 -slack_lesser_than 0] {
puts $f "[get_property SLACK $p] [get_property LOGIC_LEVELS $p] [get_property STARTPOINT_PIN $p] [get_property ENDPOINT_PIN $p]"
}
close $f
set seen [dict create]
foreach p [get_timing_paths -quiet -delay_type max -max_paths 100000 -slack_lesser_than 0] {
  set pin [get_property STARTPOINT_PIN $p]
  set key [lindex [split $pin /] end-1]
  regsub {\[.*$} $key {} key
  if {![dict exists $seen $key]} {
    report_timing -of_objects $p -append -file examples.rpt
    dict set seen $key 1
  }
}
