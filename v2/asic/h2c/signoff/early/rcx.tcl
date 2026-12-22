# Early look: SPEF straight from the edited layout. Env: ODB RULES TLEF SPEF
# The DB carries the nominal tech LEF. -lef_res takes wire and via resistance from it, so the corner's values are loaded first
# (max: vias 2.3 to 5 times and wires 1.16 to 1.33 times nominal). Gives the same SPEF as the sign-off RCX step, which re-reads the DEF.
read_db $::env(ODB)
set tech [[ord::get_db] getTech]
set count 0
set f [open $::env(TLEF)]
foreach line [split [read $f] \n] {
    if {[regexp {^\s*LAYER\s+(\S+)} $line -> name]} {set layer [$tech findLayer $name]}
    if {[regexp {^\s*RESISTANCE\s+(?:RPERSQ\s+)?([\d.]+)\s*;} $line -> r]} {$layer setResistance $r; incr count}
}
close $f
if {$count != 11} {error "expected 11 layer resistances, found $count"}
define_process_corner -ext_model_index 0 CURRENT
extract_parasitics -ext_model_file $::env(RULES) -lef_res
write_spef $::env(SPEF)
