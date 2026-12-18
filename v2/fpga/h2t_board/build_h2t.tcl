# Fault-V 2.0 H2T on PYNQ-Z2: copy of fpga/g8_board/build.tcl (pinned, unchanged) with the H2T RTL substituted:
# every source whose file name exists in rtl/h2t/ is taken from rtl/h2t/, and the H2T-only modules are added.
# Same PS7 / AXI / fv2_board_payload boundary, preset and constraints as G8 (read from ../g8_board).
# Original G8 header follows.
# Fault-V 2.0 G8 (E36/E37): PYNQ-Z2 board build of one integrated candidate at one PL clock.
# Every candidate has the same boundary: PS7 (1.0 PS preset) -> M_AXI_GP0 -> AXI interconnect -> fv2_board_payload
# (rtl/board, AXI4-Lite boot/FIFO/receipt wrapper) around the candidate SoC; FCLK0 is the only PL clock.
# Usage (any working directory; run each build in its own directory so parallel builds do not share .Xil):
#   vivado -mode batch -source build.tcl -tclargs <tag> <MHz> <core> [K:V ...]
#     core: v1_zmmul_p (2.0 SoC on that host core) or v1:<dir> (1.0 reference SoC, build-only baseline)
#     K:V : fv2_board_payload parameters (SEQ_W, SEQ_QD, SEQ_P, SEQ_CERT, SEQ_CSCHEME, DMEM_DELAY, CAND_ID)
# Output: out/<tag>/ {<tag>.bit, <tag>.hwh, timing/drc/methodology/route/util/check_timing/clocks reports,
#                    build.json (checks + identity), sources.sha256}. The build is NOT rejected on failure: every
#                    check is recorded in build.json ("pass": false) so failed sweep points stay in the raw table.
set tag   [lindex $argv 0]
set mhz   [lindex $argv 1]
set core  [lindex $argv 2]
set gens  [lrange $argv 3 end]
set here  [file dirname [file normalize [info script]]]
set g8    [file normalize $here/../g8_board]
set R     [file normalize $here/../../rtl]
set out   $here/out/$tag
file mkdir $out
set_param general.maxThreads 2

# ---------------- sources ----------------
set v1 0
if {[string match v1:* $core]} { set v1 1; set cdir [file normalize $R/[string range $core 3 end]] } else { set cdir $R/$core }
set files [list $cdir/fault_v_pkg.sv $cdir/a_stream_pkg.sv]
foreach f [lsort [glob $cdir/*.sv]] {
  if {[file tail $f] ni {fault_v_pkg.sv a_stream_pkg.sv fault_v_soc.sv fault_v_asic_top.sv}} { lappend files $f }
}
if {$v1} {
  lappend files $cdir/fault_v_soc.sv
} else {
  foreach f {feed/fv2_dot_engine2.sv state/fv2_ring_chk.sv bounds/fv2_cert_unit.sv state/fv2_seq.sv soc/fv2_mem.sv
             soc/fv2_mmio.sv soc/fv2_soc.sv} { lappend files $R/$f }
}
lappend files $R/fpga/sky130_sram_fpga.sv $R/board/fv2_board_impl.sv
set h2t {}
foreach f $files {
  set alt $R/h2t/[file tail $f]
  if {[file exists $alt]} { lappend h2t $alt } else { lappend h2t $f }
}
foreach m {h2t_csr.sv h2t_clint.sv h2t_plic.sv h2t_div.sv h2t_pmp.sv} { lappend h2t $R/h2t/$m }
set files $h2t
puts "H2T sources: $files"
set shell $R/board/fv2_board_payload.v

create_project $tag $here/proj/$tag -part xc7z020clg400-1 -force
set_property target_language Verilog [current_project]
add_files $files
set_property file_type SystemVerilog [get_files *.sv]
add_files $shell
add_files -fileset constrs_1 $g8/pynq_z2_g8.xdc
update_compile_order -fileset sources_1

# ---------------- block design ----------------
create_bd_design board
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 ps7]
source $g8/ps_preset.tcl
set filtered {}
set props [list_property $ps]
foreach {key value} $ps_preset {
  if {[lsearch -exact $props $key] >= 0 && ![regexp {CONFIG.PCW_[MS]_AXI_.*_FREQMHZ|CONFIG.PCW_NUM_F2P_INTR_INPUTS|CONFIG.PCW_ACT_} $key]} {
    lappend filtered $key $value
  }
}
set_property -dict $filtered $ps
set_property -dict [list CONFIG.PCW_USE_M_AXI_GP0 1 CONFIG.PCW_USE_M_AXI_GP1 0 CONFIG.PCW_USE_S_AXI_GP0 0 \
  CONFIG.PCW_USE_S_AXI_GP1 0 CONFIG.PCW_USE_S_AXI_HP0 0 CONFIG.PCW_USE_S_AXI_HP1 0 CONFIG.PCW_USE_S_AXI_HP2 0 \
  CONFIG.PCW_USE_S_AXI_HP3 0 CONFIG.PCW_USE_S_AXI_ACP 0 CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ $mhz \
  CONFIG.PCW_EN_CLK0_PORT 1 CONFIG.PCW_EN_CLK1_PORT 0 CONFIG.PCW_EN_CLK2_PORT 0 CONFIG.PCW_EN_CLK3_PORT 0 \
  CONFIG.PCW_EN_RST0_PORT 1] $ps
make_bd_intf_pins_external [get_bd_intf_pins ps7/DDR]
make_bd_intf_pins_external [get_bd_intf_pins ps7/FIXED_IO]
set bus [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_bus]
set_property CONFIG.NUM_MI 1 $bus
set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 fabric_reset]
set one [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant:1.1 constant_one]
set_property CONFIG.CONST_VAL 1 $one
set fv [create_bd_cell -type module -reference fv2_board_payload fault_v]
set cfg [list CONFIG.V1SOC $v1 CONFIG.UART_CLKS_PER_BIT [expr {int($mhz * 1000000 / 115200)}]]
foreach kv $gens { lassign [split $kv :] k v; lappend cfg CONFIG.$k $v }
set_property -dict $cfg $fv
connect_bd_intf_net [get_bd_intf_pins ps7/M_AXI_GP0] [get_bd_intf_pins axi_bus/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_bus/M00_AXI] [get_bd_intf_pins fault_v/S_AXI]
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins ps7/M_AXI_GP0_ACLK] [get_bd_pins axi_bus/ACLK] \
  [get_bd_pins axi_bus/S00_ACLK] [get_bd_pins axi_bus/M00_ACLK] [get_bd_pins fabric_reset/slowest_sync_clk] \
  [get_bd_pins fault_v/clk]
connect_bd_net [get_bd_pins ps7/FCLK_RESET0_N] [get_bd_pins fabric_reset/ext_reset_in]
connect_bd_net [get_bd_pins constant_one/dout] [get_bd_pins fabric_reset/dcm_locked]
connect_bd_net [get_bd_pins fabric_reset/interconnect_aresetn] [get_bd_pins axi_bus/ARESETN]
connect_bd_net [get_bd_pins fabric_reset/peripheral_aresetn] [get_bd_pins axi_bus/S00_ARESETN] \
  [get_bd_pins axi_bus/M00_ARESETN] [get_bd_pins fault_v/resetn]
foreach {p d w} {btn_reset I 0 led O 4 uart_tx O 0} {
  if {$w} { create_bd_port -dir $d -from [expr {$w - 1}] -to 0 $p } else { create_bd_port -dir $d $p }
  connect_bd_net [get_bd_pins fault_v/$p] [get_bd_ports $p]
}
assign_bd_address -offset 0x43C00000 -range 64K -target_address_space [get_bd_addr_spaces ps7/Data] [get_bd_addr_segs fault_v/S_AXI/reg0]
validate_bd_design
save_bd_design
generate_target all [get_files board.bd]
make_wrapper -files [get_files board.bd] -top
add_files [glob $here/proj/$tag/$tag.gen/sources_1/bd/board/hdl/board_wrapper.v]
set_property top board_wrapper [current_fileset]
update_compile_order -fileset sources_1
set act_mhz [get_property CONFIG.PCW_ACT_FPGA0_PERIPHERAL_FREQMHZ $ps]
puts "G8 FCLK0 requested $mhz MHz, actual $act_mhz MHz"

# ---------------- implementation ----------------
launch_runs synth_1 -jobs 2
wait_on_run synth_1
set synth_ok [expr {[get_property PROGRESS [get_runs synth_1]] eq "100%"}]
set impl_ok 0
if {$synth_ok} {
  launch_runs impl_1 -to_step write_bitstream -jobs 2
  wait_on_run impl_1
  set impl_ok [expr {[get_property PROGRESS [get_runs impl_1]] eq "100%"}]
}
set res [dict create tag $tag requested_mhz $mhz actual_mhz $act_mhz core $core v1soc $v1 generics $gens \
         synth_ok $synth_ok impl_ok $impl_ok vivado [version -short]]
if {$impl_ok} {
  open_run impl_1
  report_timing_summary -delay_type min_max -report_unconstrained -max_paths 5 -file $out/timing.rpt
  report_clocks -file $out/clocks.rpt
  check_timing -verbose -file $out/check_timing.rpt
  report_drc -file $out/drc.rpt
  report_methodology -file $out/methodology.rpt
  report_route_status -file $out/route.rpt
  report_utilization -file $out/util.rpt
  report_utilization -hierarchical -hierarchical_depth 3 -file $out/util_hier.rpt
  # timing
  set wns [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
  set whs [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
  set tns 0.0; set ths 0.0
  foreach p [get_timing_paths -delay_type max -max_paths 100000 -slack_lesser_than 0] { set tns [expr {$tns + [get_property SLACK $p]}] }
  foreach p [get_timing_paths -delay_type min -max_paths 100000 -slack_lesser_than 0] { set ths [expr {$ths + [get_property SLACK $p]}] }
  # unconstrained endpoints / missing clocks (check_timing categories)
  set ct [read [set fh [open $out/check_timing.rpt]]]; close $fh
  set unc {}
  foreach k {no_clock unconstrained_internal_endpoints no_input_delay no_output_delay multiple_clock generated_clocks loops partial_input_delay partial_output_delay latch_loops} {
    if {[regexp "There (?:is|are) (\\d+) \[^\\n\]*?\\($k\\)" $ct -> n]} { lappend unc $k $n }
  }
  # DRC
  set drc_err 0; set drc_cw 0
  foreach v [get_drc_violations -quiet] {
    set s [get_property SEVERITY $v]
    if {$s eq "Error"} { incr drc_err } elseif {$s eq "Critical Warning"} { incr drc_cw }
  }
  # utilization (percent of the xc7z020)
  set util {}
  foreach {name pat} {LUT {Slice LUTs} FF {Slice Registers} BRAM {Block RAM Tile} DSP {DSPs}} {
    set u [read [set fh [open $out/util.rpt]]]; close $fh
    if {[regexp "\\|\\s*$pat\\s*\\|\\s*(\[0-9.\]+)\\s*\\|\[^\\n\]*?(\[0-9.\]+)\\s*\\|\\s*\\n" $u -> used pct]} { lappend util $name [list $used $pct] }
  }
  set maxpct 0
  foreach {n v} $util { if {[lindex $v 1] > $maxpct} { set maxpct [lindex $v 1] } }
  set timing_ok [expr {$wns >= 0 && $whs >= 0 && $tns == 0 && $ths == 0}]
  dict set res wns $wns; dict set res whs $whs; dict set res tns $tns; dict set res ths $ths
  dict set res check_timing $unc; dict set res drc_errors $drc_err; dict set res drc_critical $drc_cw
  dict set res util $util; dict set res util_max_pct $maxpct; dict set res timing_ok $timing_ok
  dict set res pass [expr {$timing_ok && $drc_err == 0 && $maxpct <= 90}]
  file copy -force $here/proj/$tag/$tag.runs/impl_1/board_wrapper.bit $out/$tag.bit
  file copy -force $here/proj/$tag/$tag.gen/sources_1/bd/board/hw_handoff/board.hwh $out/$tag.hwh
} else {
  dict set res pass 0
}
# identity: every RTL/constraint/Tcl input
set fh [open $out/sources.list w]
foreach f [concat $files [list $shell $g8/pynq_z2_g8.xdc $g8/ps_preset.tcl $here/build_h2t.tcl]] { puts $fh $f }
close $fh
set fh [open $out/build.tcl.dict w]; puts $fh $res; close $fh
puts "H2T BUILD $tag: $res"
