proc register_dut {} {
    current_scope /tb_gls/dut
    set nets [get_objects *]
    set count [llength $nets]
    for {set i 0} {$i < $count} {incr i 1000} {
        log_saif [lrange $nets $i [expr {$i+999}]]
    }
}
run 1344880 ns
open_saif w33622_33672.saif
register_dut
run 2000 ns
close_saif
open_saif w33672_33722.saif
register_dut
run 2000 ns
close_saif
open_saif w33722_33772.saif
register_dut
run 2000 ns
close_saif
open_saif w33772_33822.saif
register_dut
run 2000 ns
close_saif
open_saif w33822_33872.saif
register_dut
run 2000 ns
close_saif
open_saif w33872_33922.saif
register_dut
run 2000 ns
close_saif
open_saif w33922_33972.saif
register_dut
run 2000 ns
close_saif
open_saif w33972_34022.saif
register_dut
run 2000 ns
close_saif
open_saif w34022_34072.saif
register_dut
run 2000 ns
close_saif
open_saif w34072_34122.saif
register_dut
run 2000 ns
close_saif
open_saif w34122_34172.saif
register_dut
run 2000 ns
close_saif
open_saif w34172_34222.saif
register_dut
run 2000 ns
close_saif
open_saif w34222_34272.saif
register_dut
run 2000 ns
close_saif
open_saif w34272_34322.saif
register_dut
run 2000 ns
close_saif
open_saif w34322_34372.saif
register_dut
run 2000 ns
close_saif
open_saif w34372_34422.saif
register_dut
run 2000 ns
close_saif
open_saif w34422_34472.saif
register_dut
run 2000 ns
close_saif
open_saif w34472_34522.saif
register_dut
run 2000 ns
close_saif
open_saif w34522_34572.saif
register_dut
run 2000 ns
close_saif
open_saif w34572_34622.saif
register_dut
run 2000 ns
close_saif
run -all
quit
