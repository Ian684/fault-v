# H2 port of H1 eco/rc_repair.tcl, invoked via rc_cli_h2.py.
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
source $::env(SCRIPTS_DIR)/openroad/common/resizer.tcl
read_current_odb
set_thread_count 8
set_propagated_clock [all_clocks]
set_dont_touch_objects
source $::env(RC_PLAN_TCL)
set tag $::env(RC_TAG)
set dbu [expr {double([$::block getDbUnitsPerMicron])}]

# insert_buffer does not always keep -buffer_name: take the instance it returns and insist it exists in the database
proc ins_buf {args} {
    puts "+ insert_buffer $args"
    set rv [insert_buffer {*}$args]
    if {$rv eq "" || $rv eq "NULL"} {error "insert_buffer returned nothing: $args"}
    set name [get_full_name $rv]
    if {[$::block findInst $name] eq "NULL"} {error "insert_buffer result '$name' is not in the database"}
    puts "RC_INSERTED $name"
    return $name
}
proc inst_sig {inst} { return [list [[$inst getMaster] getName] [$inst getLocation] [$inst getOrient]] }
proc editable {inst} {
    set master [[$inst getMaster] getName]
    return [expr {[string match sky130_fd_sc_hd__* $master] && ![string match *__diode_* $master]}]
}
set before [dict create]
foreach inst [$::block getInsts] { dict set before [$inst getName] [inst_sig $inst] }

foreach row $rc_resize_rows {
    lassign $row name old new
    set inst [$::block findInst $name]
    if {$inst eq "NULL" || [[$inst getMaster] getName] ne $old} {error "Unexpected resize source $name"}
    if {[[$::block getDataBase] findMaster $new] eq "NULL"} {error "Missing replacement $new"}
    if {![editable $inst] || ![regexp {^(.+)_([0-9]+)$} $old -> family drive]
        || ![regexp {^(.+)_([0-9]+)$} $new -> target size] || $family ne $target || $size <= $drive} {
        error "Unsafe resize $name"
    }
    foreach t [$inst getITerms] {
        set net [$t getNet]
        if {[$t getIoType] eq "OUTPUT" && $net ne "NULL" && [$net getSigType] eq "CLOCK"
            && $family ne "sky130_fd_sc_hd__clkbuf"} {error "Not a clock buffer $name"}
    }
    log_cmd replace_cell $name $new
}

foreach row $rc_rebuffer_rows {
    lassign $row index iname pname
    set inst [$::block findInst $iname]
    if {$inst eq "NULL"} {error "Missing rebuffer driver $iname"}
    set net [[$inst findITerm $pname] getNet]
    if {![editable $inst] || [$net getSigType] ne "SIGNAL"} {error "Protected driver or net $iname"}
    if {[llength [$net getBTerms]] != 0} {error "Rebuffer net of $iname reaches a port"}
    lassign [$inst getLocation] dx dy
    set near [list [expr {$dx / $dbu}] [expr {$dy / $dbu}]]
    puts "RC_REBUFFER $iname net=[$net getName] driver_at=$near"
    # one strong buffer right at the weak driver, driving the whole net (rc1 attempt with -load_pins <all sinks> plus a
    # second repeater did not create the named instance; the sinks are close, the wire is long because of a detour)
    set stanet [get_nets [$net getName]]
    if {[llength $stanet] != 1} {error "Missing exact net of $iname"}
    set bname [format %s_rebuf_%s $tag $index]
    ins_buf -buffer_cell sky130_fd_sc_hd__buf_4 -net $stanet -location $near \
        -buffer_name $bname -net_name [format %s_rebuf_net_%s $tag $index]
    if {[[$inst findITerm $pname] getNet] eq "NULL" || [llength [[[$inst findITerm $pname] getNet] getITerms]] != 2} {
        error "Driver $iname does not drive only $bname after rebuffering"
    }
}

# Clock split (plan 'split'): the driver keeps loads within 50 um of itself; the other loads are grouped by the side of
# the driver they are on (x), and each group gets a clkbuf_16 halfway between the driver and the group centroid.
if {![info exists rc_split_rows]} {set rc_split_rows {}}
foreach row $rc_split_rows {
    lassign $row index iname pname
    set inst [$::block findInst $iname]
    if {$inst eq "NULL"} {error "Missing split driver $iname"}
    set dterm [$inst findITerm $pname]
    set net [$dterm getNet]
    if {[$net getSigType] ne "CLOCK" || [llength [$net getBTerms]] != 0} {error "Split net of $iname is not an internal clock net"}
    lassign [$dterm getAvgXY] ok dx dy
    if {!$ok} {error "Cannot locate split driver $iname"}
    set groups [dict create]
    foreach t [$net getITerms] {
        if {[$t getIoType] ne "INPUT"} {continue}
        lassign [$t getAvgXY] ok x y
        if {!$ok} {error "Cannot locate split load"}
        if {abs($x - $dx) < 50 * $dbu && abs($y - $dy) < 50 * $dbu} {continue}
        set side [expr {$x >= $dx ? "e" : "w"}]
        dict lappend groups $side [list [$t getInst] [$t getMTerm] $x $y]
    }
    dict for {side loads} $groups {
        set pins {}; set sx 0.0; set sy 0.0
        foreach l $loads {
            lassign $l li lm x y
            lappend pins [get_pins [format %s/%s [$li getName] [$lm getName]]]
            set sx [expr {$sx + $x}]; set sy [expr {$sy + $y}]
        }
        set n [llength $loads]
        set loc [list [expr {($dx + $sx / $n) / 2 / $dbu}] [expr {($dy + $sy / $n) / 2 / $dbu}]]
        puts "RC_SPLIT $iname side=$side loads=$n at=$loc"
        set b [ins_buf -buffer_cell sky130_fd_sc_hd__clkbuf_16 -load_pins $pins -location $loc \
            -buffer_name [format %s_csplit_%s_%s $tag $index $side] -net_name [format %s_csplit_net_%s_%s $tag $index $side]]
        set bnet [[[$::block findInst $b] findITerm X] getNet]
        $bnet setSigType CLOCK
        if {[llength [$bnet getITerms]] != $n + 1} {error "Split group $side of $iname did not move all its loads"}
    }
}

foreach row $rc_hold_rows {
    lassign $row index pin_name instance_name port_name count
    set load [get_pins $pin_name]
    if {[llength $load] != 1} {error "Missing exact hold pin $index"}
    set dbpin [[$::block findInst $instance_name] findITerm $port_name]
    if {![editable [$dbpin getInst]] || [[$dbpin getNet] getSigType] ne "SIGNAL"
        || [$dbpin getIoType] ne "INPUT"} {error "Protected delay sink $pin_name"}
    lassign [$dbpin getAvgXY] ok x y
    if {!$ok} {error "Cannot locate hold sink"}
    set loc [list [expr {$x / $dbu}] [expr {$y / $dbu}]]
    for {set k 0} {$k < $count} {incr k} {
        ins_buf -buffer_cell sky130_fd_sc_hd__dlygate4sd3_1 -load_pins $load -location $loc \
            -buffer_name [format %s_hold_%s_%s $tag $index $k] -net_name [format %s_hold_net_%s_%s $tag $index $k]
    }
    set hnet [$dbpin getNet]
    if {[llength [$hnet getITerms]] != 2 || [llength [$hnet getBTerms]] != 0} {error "Hold sink $index is not isolated behind its delay cell"}
}
# Bound legalization as in H2 place_eco.tcl. Keep antenna and macro sites fixed.
set locked {}
foreach inst [$::block getInsts] {
    if {![editable $inst] && ![$inst isFixed]} {
        dict set locked [$inst getName] [$inst getPlacementStatus]
        $inst setPlacementStatus LOCKED
    }
}
detailed_placement -max_displacement {10 10}
dict for {name status} $locked { [$::block findInst $name] setPlacementStatus $status }
check_placement -verbose
global_connect

set dirty [dict create]
set changed 0; set moved 0; set added 0
foreach inst [$::block getInsts] {
    set name [$inst getName]
    if {![dict exists $before $name]} {
        incr added
    } elseif {[dict get $before $name] eq [inst_sig $inst]} {
        continue
    } elseif {[lindex [dict get $before $name] 0] ne [[$inst getMaster] getName]} {
        incr changed
    } else {
        incr moved
    }
    if {![editable $inst]} {error "Protected instance changed $name"}
    foreach t [$inst getITerms] {
        set net [$t getNet]
        if {$net eq "NULL" || [$net getSigType] in {POWER GROUND}} {continue}
        dict set dirty [$net getName] 1
    }
}
foreach net [$::block getNets] {
    if {[$net getSigType] in {POWER GROUND}} {continue}
    if {[$net getWire] eq "NULL" && [llength [$net getITerms]] + [llength [$net getBTerms]] >= 2} { dict set dirty [$net getName] 1 }
}
# Clock nets to reroute without a cell change (plan 'reroute'); plans made before this list existed have none.
if {![info exists rc_reroute_rows]} {set rc_reroute_rows {}}
foreach row $rc_reroute_rows {
    lassign $row name
    set net [$::block findNet $name]
    if {$net eq "NULL" || [$net getSigType] ne "CLOCK"} {error "Reroute net $name missing or not CLOCK"}
    if {[llength [$net getBTerms]] != 0} {error "Reroute net $name reaches a port"}
    dict set dirty $name 1
}
set destroyed 0
set f [open $::env(STEP_DIR)/dirty_nets.txt w]
foreach name [lsort [dict keys $dirty]] {
    puts $f $name
    set w [[$::block findNet $name] getWire]
    if {$w ne "NULL"} { odb::dbWire_destroy $w; incr destroyed }
}
close $f
puts "RC_ECO_RESULT resized=$changed added=$added moved=$moved dirty_nets=[dict size $dirty] wires_destroyed=$destroyed"
if {$changed != [llength $rc_resize_rows]} {error "Resize count mismatch"}
unset_dont_touch_objects
write_views
