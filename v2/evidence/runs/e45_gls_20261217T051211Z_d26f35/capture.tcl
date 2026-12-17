proc register_dut {} {
    current_scope /tb_gls/dut
    set nets [get_objects *]
    set count [llength $nets]
    puts "DUT objects $count"
    for {set i 0} {$i < $count} {incr i 1000} {
        log_saif [lrange $nets $i [expr {$i+999}]]
        if {$i % 100000 == 0} {puts "Registered from $i"}
    }
}
run 984880 ns
open_saif active.saif
register_dut
run 837520 ns
close_saif
run 1360 ns
open_saif idle.saif
register_dut
run 40000 ns
close_saif
run -all
quit
