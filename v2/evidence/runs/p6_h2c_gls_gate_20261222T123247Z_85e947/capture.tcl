proc dut_nets {} {
  current_scope /tb_gls/dut
  set nets [get_objects *]
  set n [llength $nets]
  for {set i 0} {$i < $n} {incr i 1000} {log_saif [lrange $nets $i [expr {$i+999}]]}
  puts "DUT objects $n"
}
run 2185360 ns
open_saif active.saif
dut_nets
run 1701840 ns
close_saif
run 22480 ns
open_saif idle.saif
dut_nets
run 40000 ns
close_saif
run -all
quit
