proc register_dut {} {
    current_scope /tb_gls/dut
    set nets [get_objects *]
    set count [llength $nets]
    for {set i 0} {$i < $count} {incr i 1000} {
        log_saif [lrange $nets $i [expr {$i+999}]]
    }
}
run 984880 ns
open_saif w24622_25622.saif
register_dut
run 40000 ns
close_saif
open_saif w25622_26622.saif
register_dut
run 40000 ns
close_saif
open_saif w26622_27622.saif
register_dut
run 40000 ns
close_saif
open_saif w27622_28622.saif
register_dut
run 40000 ns
close_saif
open_saif w28622_29622.saif
register_dut
run 40000 ns
close_saif
open_saif w29622_30622.saif
register_dut
run 40000 ns
close_saif
open_saif w30622_31622.saif
register_dut
run 40000 ns
close_saif
open_saif w31622_32622.saif
register_dut
run 40000 ns
close_saif
open_saif w32622_33622.saif
register_dut
run 40000 ns
close_saif
open_saif w33622_34622.saif
register_dut
run 40000 ns
close_saif
open_saif w34622_35622.saif
register_dut
run 40000 ns
close_saif
open_saif w35622_36622.saif
register_dut
run 40000 ns
close_saif
open_saif w36622_37622.saif
register_dut
run 40000 ns
close_saif
open_saif w37622_38622.saif
register_dut
run 40000 ns
close_saif
open_saif w38622_39622.saif
register_dut
run 40000 ns
close_saif
open_saif w39622_40622.saif
register_dut
run 40000 ns
close_saif
open_saif w40622_41622.saif
register_dut
run 40000 ns
close_saif
open_saif w41622_42622.saif
register_dut
run 40000 ns
close_saif
open_saif w42622_43622.saif
register_dut
run 40000 ns
close_saif
open_saif w43622_44622.saif
register_dut
run 40000 ns
close_saif
open_saif w44622_45560.saif
register_dut
run 37520 ns
close_saif
run -all
quit
