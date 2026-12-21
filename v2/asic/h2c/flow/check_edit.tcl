set dir runs/h2c_r5
read_db $dir/edit.odb
set_thread_count 8
puts "routed [design_is_routed -verbose]"
drt::check_drc -output_file $dir/check.drc
