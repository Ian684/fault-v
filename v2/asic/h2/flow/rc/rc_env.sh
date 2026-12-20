#!/usr/bin/env bash
# Sourced before changing directory. ECO output tags are h2_eco_r* for both cores.
PPA=${FV2_PPA:-h2}
top=${FV2_TOP:-fault_v_asic_top}
impl=p860x590k5r
route_run=h2b_route
if [[ $PPA == h2c ]]; then
    impl=h2c_c4j
    route_run=h2_route
    [[ $top == fault_v_h2c_top ]] || { echo "Set FV2_TOP=fault_v_h2c_top for h2c" >&2; exit 2; }
fi
